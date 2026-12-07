"""Valida polígonos y obtiene área, centroide e inercias sin rectángulos equivalentes."""

import math
import numpy as np
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union
from shapely.geometry.polygon import orient


def ring_integrals(ring):
    a = np.asarray(ring, dtype=float)
    b = np.roll(a, -1, axis=0)
    cross = a[:, 0] * b[:, 1] - b[:, 0] * a[:, 1]
    area = cross.sum() / 2
    first = ((a + b) * cross[:, None]).sum(axis=0) / 6
    xx = ((a[:, 0] ** 2 + a[:, 0] * b[:, 0] + b[:, 0] ** 2) * cross).sum() / 12
    yy = ((a[:, 1] ** 2 + a[:, 1] * b[:, 1] + b[:, 1] ** 2) * cross).sum() / 12
    xy = ((2 * a[:, 0] * a[:, 1] + a[:, 0] * b[:, 1] + b[:, 0] * a[:, 1] + 2 * b[:, 0] * b[:, 1]) * cross).sum() / 24
    return np.array([area, *first, xx, yy, xy])


def polygons(section):
    result = []
    for outer, holes in section.regions:
        coordinates = [point for ring in (outer, *holes) for point in ring]
        if any(len(point) != 2 or not all(math.isfinite(v) for v in point) for point in coordinates):
            raise ValueError("Los contornos requieren coordenadas XY finitas.")
        poly = Polygon(outer, holes)
        if not poly.is_valid or poly.area <= 1e-8:
            raise ValueError("Contorno inválido, cruzado, vacío o hueco fuera del concreto.")
        result.append(orient(poly, 1))
    if abs(sum(p.area for p in result) - unary_union(result).area) > 1e-7:
        raise ValueError("Las regiones de concreto se superponen.")
    shape = unary_union(result)
    disks = []
    for bar in section.bars:
        disk = Point(bar.x, bar.y).buffer(bar.diameter / 2, resolution=32)
        if not shape.buffer(1e-8).covers(disk) or shape.boundary.distance(Point(bar.x, bar.y)) < bar.diameter / 2 - 1e-8:
            raise ValueError(f"Barra fuera del concreto o dentro de un hueco: {bar.tag}")
        if any(disk.intersection(other).area > 1e-7 for other in disks):
            raise ValueError(f"Barras duplicadas o superpuestas: {bar.tag}")
        disks.append(disk)
    return result


def properties(section):
    total = np.zeros(6)
    for poly in polygons(section):
        for ring in (poly.exterior, *poly.interiors):
            total += ring_integrals(list(ring.coords)[:-1])
    area, sx, sy, xx, yy, xy = total
    center = np.array([sx, sy]) / area
    inertia = np.array([[xx, xy], [xy, yy]]) - area * np.outer(center, center)
    if np.linalg.det(inertia) <= 0:
        raise ValueError("Sección sin rigidez biaxial positiva.")
    return {"area_cm2": float(area), "centroid_cm": center, "inertia_cm4": inertia, "steel_cm2": sum(b.area for b in section.bars)}


def vertices(section):
    return np.asarray([p for outer, _ in section.regions for p in outer], dtype=float)


def stress_extremes(section, p, m2, m3):
    """Entrada tf y tf m. Esfuerzo con tracción positiva en kgf/cm²."""
    prop = properties(section)
    gradient = np.linalg.solve(prop["inertia_cm4"], np.array([-m3, m2]) * 100000)
    values = p * 1000 / prop["area_cm2"] + (vertices(section) - prop["centroid_cm"]) @ gradient
    return float(values.min()), float(values.max())
