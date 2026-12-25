"""Referencias nativas de piers y secciones SD; lecturas sin editar el modelo."""

import math
from datetime import datetime, timezone
from axis.data.etabs_table_reader import get_table


def planar_geometry(sap, rows, pier, story, count, angle, length_m):
    if rows is None or not {"PierName", "Story", "UniqueName"}.issubset(rows.columns):
        return {"planar": None}
    names = rows[(rows["PierName"].astype(str) == pier) & (rows["Story"].astype(str) == story)]["UniqueName"].astype(str).tolist()
    if len(names) != count:
        return {"planar": None}
    coordinates = []
    try:
        for name in names:
            number, points, code = sap.AreaObj.GetPoints(name)
            if code != 0 or number != len(points):
                raise ValueError("Contorno analítico incompleto.")
            for point in points:
                x, y, z, code = sap.PointObj.GetCoordCartesian(point)
                if code != 0 or not all(math.isfinite(v) for v in (x, y, z)):
                    raise ValueError("Coordenadas analíticas incompletas.")
                coordinates.append((x * length_m, y * length_m))
        normal = (-math.sin(math.radians(angle)), math.cos(math.radians(angle)))
        projections = [x * normal[0] + y * normal[1] for x, y in coordinates]
        return {"planar": max(projections) - min(projections) <= 1e-7, "area_names": names}
    except (ValueError, TypeError, AttributeError) as exc:
        return {"planar": None, "geometry_error": str(exc)}


def editing_rows(sap, key):
    version, fields, count, values, code = sap.DatabaseTables.GetTableForEditingArray(key, GroupName="")
    if code != 0 or not fields or len(values) != count * len(fields):
        raise ValueError(f"No se pudo leer la referencia nativa {key}.")
    width = len(fields)
    return [{key: value for key, value in zip(fields, values[i * width : (i + 1) * width]) if key} for i in range(count)]


def read_reference_snapshot(sap, piers, length_m):
    result = {
        "piers": {},
        "sections": {},
        "source": "ETABS native API and precision editing tables",
        "model": sap.GetModelFilename(),
        "captured_utc": datetime.now(timezone.utc).isoformat(),
    }
    areas = get_table("Area Assignments - Pier Labels", log=False, use_cache=False, preserve_units=True)
    for pier in piers:
        try:
            values = sap.PierLabel.GetSectionProperties(pier)
            if len(values) != 17 or values[-1] != 0 or values[0] < 1:
                raise ValueError("Pier sin propiedades nativas disponibles.")
            if any(len(values[k]) != values[0] for k in (1, 2, 10, 11, 12, 13, 14, 15)):
                raise ValueError("Propiedades nativas de pier incompletas.")
            stories = {}
            for i, name in enumerate(values[1][: values[0]]):
                bottom = [float(values[k][i]) * length_m for k in (10, 11, 12)]
                top = [float(values[k][i]) * length_m for k in (13, 14, 15)]
                angle = float(values[2][i])
                if not all(math.isfinite(v) for v in [angle, *bottom, *top]):
                    raise ValueError("Referencia nativa no finita.")
                stories[name] = {
                    "axis_angle_deg": angle,
                    "Bottom": bottom,
                    "Top": top,
                    "vertical": math.hypot(top[0] - bottom[0], top[1] - bottom[1]) <= 1e-8,
                    "Bottom_dimensions_cm": [float(values[k][i]) * length_m * 100 for k in (5, 6)],
                    "Top_dimensions_cm": [float(values[k][i]) * length_m * 100 for k in (7, 8)],
                }
                stories[name].update(planar_geometry(sap, areas, pier, name, values[3][i], angle, length_m))
            result["piers"][pier] = {"stories": stories}
        except Exception as exc:
            result["piers"][pier] = {"error": str(exc)}
    try:
        catalog = sap.DatabaseTables.GetAllTables()
        if len(catalog) != 6 or catalog[-1] != 0:
            raise ValueError("Catálogo nativo no disponible.")
        rows = {}
        assignments = []
        for key, empty in zip(catalog[1], catalog[4]):
            if not empty and str(key).startswith("Shear Wall Pier Design Overwrites"):
                frame = get_table(key, log=False, use_cache=False, preserve_units=True)
                if frame is None:
                    raise ValueError("Asignaciones de sección SD no disponibles.")
                assignments.extend(frame.fillna("").to_dict("records"))
            if not empty and str(key).startswith("Section Designer Shapes"):
                rows[key] = editing_rows(sap, key)
        for row in assignments:
            pier, story = str(row.get("Pier", "")), str(row.get("Story", ""))
            if pier in result["piers"] and story in result["piers"][pier].get("stories", {}):
                result["piers"][pier]["stories"][story]["sections"] = {"Bottom": row.get("PierSecBot"), "Top": row.get("PierSecTop")}
        polygon_key = "Section Designer Shapes - Concrete Polygon"
        bar_key = "Section Designer Shapes - Reinforcing - Single Bar"
        names = {r["SectionName"] for records in rows.values() for r in records if r.get("SectionType") == "Pier"}
        factor = length_m * 100
        for name in names:
            try:
                selected = {
                    key: [r for r in records if r.get("SectionType") == "Pier" and r.get("SectionName") == name]
                    for key, records in rows.items()
                }
                if any(records for key, records in selected.items() if key not in (polygon_key, bar_key)):
                    raise ValueError("La referencia SD contiene formas distintas de polígono y barras discretas.")
                polygons = selected.get(polygon_key, [])
                bars = selected.get(bar_key, [])
                if len({r["ShapeName"] for r in polygons}) != 1 or not bars:
                    raise ValueError("Se requiere un polígono SD y barras discretas.")
                if any(str(r.get("Reinforcing", "")).lower() not in ("", "no") for r in polygons):
                    raise ValueError("SD con refuerzo automático no representado por barras discretas.")
                result["sections"][name] = {
                    "polygon_cm": [[float(r["X"]) * factor, float(r["Y"]) * factor] for r in polygons],
                    "bars_cm": [
                        [float(r["XCenter"]) * factor, float(r["YCenter"]) * factor, math.sqrt(4 * float(r["Area"]) / math.pi) * factor]
                        for r in bars
                    ],
                    "axes": "SD X=local 2, SD Y=local 3; centroid origin",
                }
            except (ValueError, KeyError, TypeError) as exc:
                result["sections"][name] = {"error": str(exc)}
    except Exception as exc:
        result["error"] = str(exc)
    return result
