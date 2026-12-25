"""Publica superficies CAD por fibras para el flujo existente; no modifica propiedades ni modelos."""
import hashlib
from pathlib import Path

from axis.core.database import read_csv, read_json
from axis.application.column_cad_reference import confirmed_axes
from axis.data.column_cad_config import read_config
from axis.data.column_project import encode_csv, encode_json, publish
from axis.data.section_cache import SurfaceStore


def activate_config(project, path):
    path = Path(path).resolve()
    read_config(path)
    publish(project, {"elements/col_cad.json": encode_json({"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})})


def refresh_surfaces(project, path=None, *, builder=None, importer=None):
    active = read_json(project, "col_cad.json") or {}
    if path is None and not active:
        return {}
    path = Path(path or active["path"]).resolve()
    config, base = read_config(path)
    default_builder = builder is None
    if default_builder:
        from axis.application.section_surfaces import build_sections

        builder = build_sections
    if importer is None:
        from axis.data.cad_sections import import_section

        importer = import_section
    diagrams = read_json(project, "diagramas.json") or {}
    previous = read_json(project, "col_fibers.json") or {}
    owned = set(previous.get("sections", {}))
    prefix = config.get("diagram_prefix", "COL_")
    names = {name: prefix + name for name in config["sections"]}
    for name in names.values():
        if name not in owned and any(name + suffix in diagrams for suffix in ("_nominal", "_ultimo")):
            raise ValueError(f"El diagrama {name} pertenece a otra entrada. Cambie diagram_prefix; no se sobrescribe.")
    bundles = (builder(config, base, importer, store=SurfaceStore(Path(project) / "results" / ".surface-cache"))
               if default_builder else builder(config, base, importer))
    for name in owned:
        diagrams.pop(name + "_nominal", None)
        diagrams.pop(name + "_ultimo", None)
    metadata, runtime = {}, {}
    for section_id, bundle in bundles.items():
        name = names[section_id]
        accuracy = bundle.get("surface_accuracy", {})
        if "error" not in bundle and not all(accuracy.get(kind, {}).get("converged", False) for kind in ("nominal", "ultimate")):
            bundle = {"error": "Superficie sin convergencia de precisión.", "surface_accuracy": accuracy, "cad": bundle.get("cad", {})}
        runtime[name] = bundle
        metadata[name] = {**{k: v for k, v in bundle.items() if k not in ("engine", "surface", "capacity_cache", "nominal", "ultimate")},
                          "section_id": section_id}
        if "error" not in bundle:
            diagrams[name + "_nominal"] = bundle["nominal"]
            diagrams[name + "_ultimo"] = bundle["ultimate"]
    known = {}
    for kind in ("col_esfuerzos", "col_props"):
        for row in read_csv(project, kind):
            known.setdefault(str(row["Unique_Name"]).upper(), set()).add(str(row.get("Story", "")))
    rows = read_csv(project, "col_asignaciones")
    requested = {row["unique_name"].strip().upper() for row in config["columns"]}
    rows = [row for row in rows if str(row["Unique_Name"]).upper() not in requested]
    attestations = dict(previous.get("axis_attestations", {}))
    for source in config["columns"]:
        identity = source["unique_name"].strip().upper()
        if known and (identity not in known or (source.get("story") and source["story"] not in known[identity])):
            raise ValueError(f"Columna/piso sin correspondencia con las entradas preparadas: {source['unique_name']}.")
        axes = source.get("axes", {})
        confirmed, binding = confirmed_axes(source, runtime[names[source["section"]]], attestations.get(identity))
        if binding is not None:
            attestations[identity] = binding
        rows.append({"Unique_Name": source["unique_name"], "Diagrama_Nominal": names[source["section"]],
                     "Diagrama_Ultimo": names[source["section"]], "EjesConfirmados": confirmed,
                     "Giro": axes.get("rotation_deg", 0), "Origen2": axes.get("d2_m", 0), "Origen3": axes.get("d3_m", 0)})
    record = {"source_path": str(path), "config_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
              "config": config, "sections": metadata, "axis_attestations": attestations,
              "convention": "CAD X=+2 derecha; CAD Y=+3 arriba; centroide del concreto"}
    publish(project, {"elements/diagramas.json": encode_json(diagrams), "elements/col_asignaciones.csv": encode_csv(rows),
                      "elements/col_fibers.json": encode_json(record),
                      "elements/col_cad.json": encode_json({"path": str(path), "sha256": record["config_sha256"]})})
    return runtime
