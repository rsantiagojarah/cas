"""Fichas de secciones a partir de geometría, barras y precisión persistidas."""
from collections import Counter
import math
from pathlib import PureWindowsPath

from axis.reportes.column_report_records import display


def section_catalog(data, types):
    bundles = data.get("inputs", {}).get("fibers", {}).get("sections", {})
    result = []
    for item in types:
        name = item["Seccion"]
        bundle = bundles.get(name, {})
        definition = bundle.get("definition", {})
        bars = definition.get("bars", [])
        properties = bundle.get("properties", {})
        steel = properties.get("steel_cm2")
        area = properties.get("area_cm2", item.get("Ag"))
        diameters = Counter(round(float(bar["diameter"]) * 10, 4) for bar in bars)
        reinforcement = "; ".join(f"{count} Ø{diameter:.3f} mm" for diameter, count in sorted(diameters.items()))
        values = [("Sección", name), ("Tipo", item["Tipo"]), ("Número de elementos", str(item["Cantidad"])),
                  ("h2 / h3 [cm]", f"{display(item.get('h2'))} / {display(item.get('h3'))}"),
                  ("Área de concreto [cm²]", area), ("Acero longitudinal", reinforcement or "NO REGISTRADO"),
                  ("As [cm²]", steel), ("Cuantía As/Ag [%]", 100 * steel / float(area) if steel and area else None),
                  ("f’c / fy [kgf/cm²]", f"{display(definition.get('fc', item.get('fc')))} / "
                   f"{display(definition.get('fy', item.get('fy')))}"),
                  ("Ec / Es [kgf/cm²]", f"{display(item.get('Ec'), 'Ec')} / {display(definition.get('es'))}"),
                  ("I22 / I33 [cm⁴]", f"{display(item.get('Ix'), 'Ix')} / {display(item.get('Iy'), 'Iy')}"),
                  ("Centroide de concreto x / y [cm]", " / ".join(display(v) for v in properties.get("centroid_cm", []))),
                  ("Origen CAD", PureWindowsPath(str(bundle.get("cad", {}).get("path", ""))).name or "NO REGISTRADO")]
        if definition:
            from shapely.geometry import Point, Polygon
            from shapely.ops import unary_union

            shape = unary_union([Polygon(outer, holes) for outer, holes in definition["regions"]])
            covers = [shape.boundary.distance(Point(bar["x"], bar["y"])) - bar["diameter"] / 2 for bar in bars]
            if covers:
                values.insert(8, ("Distancia libre mínima concreto–barra longitudinal [cm]", min(covers)))
        accuracy = []
        for kind, label in (("nominal", "Nominal"), ("ultimate", "Diseño")):
            record = bundle.get("surface_accuracy", {}).get(kind, {})
            accuracy.append(dict(Superficie=label, Tolerancia=record.get("tolerance"),
                                 Error=record.get("estimated_relative_error"), Angulos=record.get("angles"),
                                 Estaciones=record.get("stations"), Estado="VERIFICADO" if record.get("converged") else "NO REGISTRADO"))
        result.append(dict(name=name, type=item["Tipo"], count=item["Cantidad"], definition=definition,
                           parameters=[dict(Parametro=k, Valor=v) for k, v in values], accuracy=accuracy,
                           algorithm=bundle.get("algorithm", ""), bars=bar_positions(bars), contours=contour_positions(definition)))
    return result


def bar_positions(bars):
    """Coordenadas exactas de todas las barras; no depende de su etiqueta CAD."""
    return [dict(Barra=f"B{i}", x=bar["x"], y=bar["y"], Diametro=bar["diameter"] * 10,
                 Area=math.pi * bar["diameter"] ** 2 / 4) for i, bar in enumerate(bars, 1)]


def contour_positions(definition):
    rows = []
    for region, (outer, holes) in enumerate(definition.get("regions", []), 1):
        for hole, ring in enumerate((outer, *holes)):
            name = f"R{region}" + (f" H{hole}" if hole else " exterior")
            rows.append(dict(Contorno=name, Coordenadas="; ".join(f"({x:.3f}, {y:.3f})" for x, y in ring)))
    return rows


def fiber_method(catalog):
    from axis.reportes.column_fiber_method import method_paragraphs

    return method_paragraphs(catalog)
