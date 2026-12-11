"""Flujo CAD→fibras→verificaciones→Word, con proveedores explícitos y snapshots persistentes."""

from datetime import datetime, timezone
import json
from pathlib import Path
from axis.data.plate_config import read_config
from axis.data.plate_forces import read_forces
from axis.data.cad_sections import import_section
from axis.data.plate_results import new_run, write_json, write_csv, export_tables
from axis.data.section_cache import SurfaceStore
from axis.application.plate_sections import build_sections
from axis.application.plate_design import design_plates
from axis.application.plate_predimension import predimension_plates
from axis.muros.plate_webs import check, status


def run_workflow(config_path, stage="verify", force_reader=read_forces, section_reader=import_section):
    config, base = read_config(config_path)
    if stage not in ("verify", "predimension"):
        raise ValueError("Etapa desconocida.")
    request = dict(config["source"])
    if request.get("kind") == "etabs":
        request["combinations"] = list(config["combinations"])
        request["reference_piers"] = [
            wall["pier"]
            for wall in config["walls"]
            if any(floor.get("axes", wall.get("axes", {})).get("mode") in ("section_designer", "global_cad") for floor in wall["stories"])
        ]
    frame, source = force_reader(request, base)
    result = {
        "schema_version": 1,
        "title": config.get("title", "Diseño de placas"),
        "stage": stage,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "config": config,
        "source": source,
        "conventions": "P<0 compresión; x=local 2; y=local 3; tf y tf m; c en cm.",
        "method": "E.060 2009, compatibilidad, fibras triangulares con bloque equivalente Whitney y barras discretas.",
    }
    output = new_run(base, config, stage)
    write_csv(output / "forces_original.csv", source.pop("original_records", []))
    frame.to_csv(output / "forces_snapshot.csv", index=False, encoding="utf-8-sig")
    result["preliminary"] = predimension_plates(config, frame, source)
    write_csv(output / "predimensionamiento.csv", result["preliminary"]["rows"])
    if stage == "verify":
        bundles = build_sections(config, base, section_reader, store=SurfaceStore(output.parent / ".surface-cache"))
        result["walls"] = design_plates(config, frame, source, bundles)
        result["sections"] = {
            name: {k: v for k, v in bundle.items() if k not in ("engine", "surface", "capacity_cache")} for name, bundle in bundles.items()
        }
        result["state"] = status(
            [check(w["pier"], True if w["state"] == "CUMPLE" else (False if w["state"] == "NO CUMPLE" else None)) for w in result["walls"]]
        )
        pier_column = next((c for c in frame.columns if str(c).replace(" ", "").replace("_", "").lower() in ("pier", "pierlabel")), None)
        if pier_column is not None:
            result["unmapped_piers"] = sorted(set(frame[pier_column].astype(str).str.strip()) - {w["pier"] for w in config["walls"]})
            if result["unmapped_piers"] and result["state"] == "CUMPLE":
                result["state"] = "SIN VERIFICAR"
        export_tables(output, result)
    else:
        result["state"] = "PREDIMENSIONAMIENTO"
    result_path = output / "results.json"
    write_json(result_path, result)
    regenerate_report(result_path)
    return result_path


def regenerate_report(result_path):
    from axis.reportes.plate_report import create_plate_report

    result_path = Path(result_path).resolve()
    data = json.loads(result_path.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1:
        raise ValueError("Resultado incompatible; se requiere schema_version=1.")
    return create_plate_report(data, result_path.parent)
