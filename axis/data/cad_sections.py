"""Adaptador CAD a contratos de sección; unidades, capas y procedencia explícitas."""

import hashlib
import json
import math
from pathlib import Path
from shapely.geometry import Polygon
from shapely.ops import unary_union
from axis.sections.models import Section, Bar
from axis.sections.geometry import properties

SCALES = {"mm": 0.1, "cm": 1.0, "m": 100.0}


def import_section(name, definition, base):
    cad = definition["cad"]
    path = (Path(base) / cad["path"]).resolve()
    if cad.get("units") not in SCALES:
        raise ValueError("Indique unidades CAD mm, cm o m; no se infieren de las cotas.")
    scale = SCALES[cad["units"]]
    layers = cad.get("layers", {})
    if not {"concrete", "bars"}.issubset(layers) or len(set(layers.values())) != len(layers):
        raise ValueError("Declare capas distintas concrete, bars y opcionalmente holes/web_bars.")
    tolerance_cm = float(cad.get("curve_tolerance_cm", 0.02))
    if not 0 < tolerance_cm <= 0.1:
        raise ValueError("La tolerancia de curvas debe ser >0 y <=0.1 cm.")
    if path.suffix.lower() == ".dxf":
        from axis.data.cad_dxf import read_dxf

        entities = read_dxf(path, set(layers.values()), tolerance_cm / scale)
    elif path.suffix.lower() == ".dwg":
        from axis.data.cad_dwg import read_dwg

        entities = read_dwg(path, set(layers.values()), tolerance_cm / scale)
    else:
        raise ValueError("La sección debe provenir de DXF o de un DWG abierto.")
    if not entities or max(e["z"] for e in entities) - min(e["z"] for e in entities) > tolerance_cm / scale:
        raise ValueError("Entidades ausentes o detalles de elevaciones distintas en las mismas capas.")
    by_role = {role: [e for e in entities if e["layer"] == layer] for role, layer in layers.items()}
    outers = []
    for role in ("concrete", "holes"):
        for entity in by_role.get(role, []):
            if entity["kind"] != "polygon":
                raise ValueError(f"La capa {role} requiere polilíneas cerradas.")
            polygon = Polygon(entity["points"])
            if not polygon.is_valid or polygon.area <= 0:
                raise ValueError(f"Contorno CAD inválido: {entity['handle']}")
            if role == "concrete":
                outers.append(polygon)
    if not outers:
        raise ValueError("La capa concrete está vacía.")
    shape = unary_union(outers)
    if abs(shape.area - sum(p.area for p in outers)) > 1e-7:
        raise ValueError("Contornos de concreto superpuestos: dibuje el perímetro real sin duplicaciones.")
    holes = [Polygon(e["points"]) for e in by_role.get("holes", [])]
    if any(not shape.contains(hole) for hole in holes) or abs(sum(h.area for h in holes) - unary_union(holes).area) > 1e-7:
        raise ValueError("Huecos fuera del concreto, superpuestos o duplicados.")
    shape = shape.difference(unary_union(holes))
    if hasattr(shape, "geoms") and len(shape.geoms) > 1 and cad.get("compatible_disconnected") is not True:
        raise ValueError("Contornos disjuntos: separe las placas o confirme compatible_disconnected para una sección compuesta compatible.")
    origin = shape.centroid.coords[0]
    angle = math.radians(float(cad.get("rotation_deg", 0)))

    def convert(point):
        x, y = ((point[i] - origin[i]) * scale for i in (0, 1))
        return (math.cos(angle) * x + math.sin(angle) * y, -math.sin(angle) * x + math.cos(angle) * y)

    parts = list(shape.geoms) if hasattr(shape, "geoms") else [shape]
    regions = tuple(
        (
            tuple(convert(p) for p in part.exterior.coords[:-1]),
            tuple(tuple(convert(p) for p in ring.coords[:-1]) for ring in part.interiors),
        )
        for part in parts
    )
    bars = []
    for role in ("bars", "web_bars"):
        for entity in by_role.get(role, []):
            if entity["kind"] != "circle":
                raise ValueError("Cada barra longitudinal debe ser un círculo, no texto ni polilínea.")
            bars.append(Bar(*convert(entity["center"]), 2 * entity["radius"] * scale, entity["handle"], role))
    section = Section(name, regions, tuple(bars), float(definition["fc"]), float(definition["fy"]), float(definition.get("es", 2000000)))
    prop = properties(section)
    payload = json.dumps(entities, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    provenance = {
        "path": str(path),
        "snapshot_sha256": hashlib.sha256(payload).hexdigest(),
        "file_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "units": cad["units"],
        "origin_cad": list(origin),
        "rotation_deg": cad.get("rotation_deg", 0),
        "entities": entities,
        "area_cm2": prop["area_cm2"],
        "steel_cm2": prop["steel_cm2"],
        "curve_tolerance_cm": tolerance_cm,
    }
    return section, provenance
