"""Fibras triangulares con integración exacta del área parcialmente comprimida."""

import numpy as np
from shapely.ops import triangulate
from axis.sections.geometry import polygons


def mesh(section, size=10.0, maximum=100000):
    if not np.isfinite(size) or size <= 0:
        raise ValueError("Tamaño de fibra inválido.")
    pending, accepted = [], []
    for poly in polygons(section):
        for candidate in triangulate(poly):
            part = candidate.intersection(poly)
            parts = list(part.geoms) if hasattr(part, "geoms") else [part]
            for piece in parts:
                if piece.geom_type != "Polygon" or piece.area < 1e-10:
                    continue
                pending.extend(np.asarray(t.exterior.coords)[:3] for t in triangulate(piece) if piece.covers(t))
    while pending:
        triangle = pending.pop()
        edges = np.roll(triangle, -1, axis=0) - triangle
        lengths = np.linalg.norm(edges, axis=1)
        if lengths.max() <= size:
            accepted.append(triangle)
        else:
            i = int(np.argmax(lengths))
            a, b, c = triangle[i], triangle[(i + 1) % 3], triangle[(i + 2) % 3]
            mid = (a + b) / 2
            pending.extend((np.array([a, mid, c]), np.array([mid, b, c])))
        if len(pending) + len(accepted) > maximum:
            raise ValueError("Malla demasiado grande; aumente fiber_size_cm.")
    triangles = np.asarray(accepted)
    area = abs(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])) / 2
    expected = sum(p.area for p in polygons(section))
    if abs(area.sum() - expected) > 1e-7 * expected:
        raise ValueError("La triangulación no conserva el área del concreto.")
    return triangles, area, triangles.mean(axis=1)


def clipped_triangle(triangle, normal, level):
    output = []
    for i, a in enumerate(triangle):
        b = triangle[(i + 1) % 3]
        da, db = a @ normal - level, b @ normal - level
        if da >= 0:
            output.append(a)
        if (da < 0) != (db < 0):
            output.append(a + (b - a) * da / (da - db))
    if len(output) < 3:
        return np.zeros(3)
    a = np.asarray(output)
    b = np.roll(a, -1, axis=0)
    cross = a[:, 0] * b[:, 1] - b[:, 0] * a[:, 1]
    value = np.array([cross.sum() / 2, *((a + b) * cross[:, None]).sum(axis=0) / 6])
    return value * (1 if value[0] >= 0 else -1)


def concrete_integrals(triangles, areas, centroids, normal, level):
    """Integración vectorizada exacta: una esquina comprimida, o el complemento de una libre."""
    distances = triangles @ normal - level
    inside = distances >= 0
    counts = inside.sum(axis=1)
    full = counts == 3
    total = np.array([areas[full].sum(), *(centroids[full] * areas[full, None]).sum(axis=0)])
    for count in (1, 2):
        mask = counts == count
        if not np.any(mask):
            continue
        vertices, signed = triangles[mask], distances[mask]
        corner = np.argmax(inside[mask] if count == 1 else ~inside[mask], axis=1)
        row = np.arange(len(vertices))
        a, b, c = (vertices[row, (corner + offset) % 3] for offset in (0, 1, 2))
        da, db, dc = (signed[row, (corner + offset) % 3] for offset in (0, 1, 2))
        first = da / (da - db)
        second = da / (da - dc)
        cut_area = areas[mask] * first * second
        cut_center = (3 * a + (b - a) * first[:, None] + (c - a) * second[:, None]) / 3
        integral = np.array([cut_area.sum(), *(cut_area[:, None] * cut_center).sum(axis=0)])
        if count == 1:
            total += integral
        else:
            total += np.array([areas[mask].sum(), *(areas[mask, None] * centroids[mask]).sum(axis=0)]) - integral
    return total


def circular_integrals(positions, radii, normal, level):
    """Concreto desplazado por las barras, con área y primer momento de segmentos circulares."""
    d = positions @ normal - level
    ratio = np.clip(d / radii, -1, 1)
    areas = radii**2 * (np.arccos(-ratio) + ratio * np.sqrt(1 - ratio**2))
    first_normal = 2 / 3 * np.maximum(0, radii**2 - d**2) ** 1.5
    first = areas[:, None] * positions + first_normal[:, None] * normal
    return np.array([areas.sum(), *first.sum(axis=0)])
