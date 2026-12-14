"""Geometría efectiva en ejes locales ETABS, sin rectángulos equivalentes de secciones especiales."""
import math
import numpy as np
from shapely.geometry import Polygon
from axis.columnas.validation import number
from axis.columnas.axes import diagram_force


def cad_depth_limits(bundle, assignment):
    """Cota geométrica superior de d en cada sentido; no sustituye el d adoptado."""
    definition = bundle.get("definition", {})
    if not definition.get("bars"):
        return {}
    angle = math.radians(number(assignment.get("Giro"), "Giro"))
    rotation = np.array([[math.cos(angle), -math.sin(angle)], [math.sin(angle), math.cos(angle)]])
    points = np.asarray([point for outer, _ in definition["regions"] for point in outer]) @ rotation.T
    bars = np.asarray([[bar["x"], bar["y"]] for bar in definition["bars"]]) @ rotation.T
    return {axis+2: min(float(bars[:, axis].max()-points[:, axis].min()),
                       float(points[:, axis].max()-bars[:, axis].min())) for axis in (0, 1)}


def shear_geometry(settings, prop, assignment, bundle, captured):
    diagram_force(assignment, 0, 0, 0)
    if settings.get("rectangular_confirmed") is not True:
        raise ValueError("El modelo de cortante requiere una sección rectangular prismática confirmada.")
    h2 = number(settings.get("h2_cm", prop.get("h2")), "h2", positive=True)
    h3 = number(settings.get("h3_cm", prop.get("h3")), "h3", positive=True)
    area = number(prop.get("Ag"), "Ag", positive=True)
    if not math.isclose(h2 * h3, area, rel_tol=1e-4):
        raise ValueError("Ag no coincide con h2×h3: sección especial o geometría inconsistente.")
    if bundle.get("error"):
        raise ValueError(bundle["error"])
    definition = bundle.get("definition", {})
    bars, points = [], None
    if definition:
        if len(definition["regions"]) != 1 or definition["regions"][0][1]:
            raise ValueError("Cortante rectangular no admite huecos ni regiones múltiples.")
        angle = math.radians(number(assignment.get("Giro"), "Giro"))
        rotation = np.array([[math.cos(angle), -math.sin(angle)], [math.sin(angle), math.cos(angle)]])
        points = np.asarray(definition["regions"][0][0]) @ rotation.T
        bounds = np.ptp(points, axis=0)
        if not np.allclose(bounds, [h2, h3], rtol=1e-4) or not math.isclose(Polygon(points).area, h2*h3, rel_tol=1e-4):
            raise ValueError("El CAD no es un rectángulo alineado con los ejes locales ETABS.")
        bars = [(np.array([bar["x"], bar["y"]]) @ rotation.T, float(bar["diameter"]) * 10) for bar in definition["bars"]]
    diameters = [diameter for _, diameter in bars]
    db_min = number(min(diameters) if diameters else settings.get("db_min_mm"), "Diámetro longitudinal mínimo", positive=True)
    db_max = number(max(diameters) if diameters else settings.get("db_max_mm"), "Diámetro longitudinal máximo", positive=True)
    if db_min > db_max:
        raise ValueError("Diámetros longitudinales mínimo y máximo inconsistentes.")
    depths = {}
    upper_bounds = cad_depth_limits(bundle, assignment)
    for axis, height in ((2, h2), (3, h3)):
        depth = number(settings.get(f"d{axis}_cm"), f"d{axis} efectivo adoptado", positive=True)
        if not depth < height:
            raise ValueError("El peralte efectivo debe ser menor que la dimensión de concreto.")
        if axis in upper_bounds and depth > upper_bounds[axis]+1e-5:
            raise ValueError(f"d{axis} supera la posición de la barra extrema del CAD ({upper_bounds[axis]:g} cm).")
        depths[f"d{axis}"] = depth
    clear = number(settings.get("clear_height_cm", captured.get("clear_height_cm")), "Altura libre entre caras", positive=True)
    cover = number(settings.get("cover_cm"), "Recubrimiento libre al estribo", positive=True)
    if 2*cover >= min(h2, h3):
        raise ValueError("El recubrimiento anula el núcleo confinado.")
    if 2*cover + 2*settings["diameter_mm"]/10 + db_max/10 >= min(h2, h3):
        raise ValueError("El estribo y las barras longitudinales no caben en la dimensión menor.")
    if bars:
        polygon = Polygon(points)
        from shapely.geometry import Point

        required = cover + settings["diameter_mm"] / 10
        if any(polygon.boundary.distance(Point(*position)) - diameter / 20 < required - 1e-5 for position, diameter in bars):
            raise ValueError("El estribo y su recubrimiento no caben entre el contorno CAD y las barras longitudinales.")
    return dict(h2=h2, h3=h3, Ag=area, db_min_mm=db_min, db_max_mm=db_max, cover_cm=cover,
                clear_height_cm=clear, Ach=(h2-2*cover)*(h3-2*cover),
                gravity_shear2_tf=settings["gravity_shear2_tf"], gravity_shear3_tf=settings["gravity_shear3_tf"], **depths)
