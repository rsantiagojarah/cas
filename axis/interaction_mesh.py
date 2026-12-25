"""Malla PMM de curvas exportadas: coordenadas y signos originales, sin simetrías."""

from __future__ import annotations

import math
import numpy as np


def build_mesh(points):
    curves = {}
    originals = []
    for point in points:
        try:
            p, m2, m3, angle = (float(point[k]) for k in ("p", "m2", "m3", "angle"))
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Cada punto requiere P, M2, M3 y ángulo de curva numéricos.") from exc
        if not all(math.isfinite(v) for v in (p, m2, m3, angle)):
            raise ValueError("La superficie contiene valores no finitos.")
        vector = (p, m2, m3)
        curves.setdefault(angle, []).append(vector)
        originals.append(dict(point))
    normalized = {}
    for angle, curve in curves.items():
        key = angle % 360.0
        if key in normalized and normalized[key] != curve:
            raise ValueError("Curvas 0/360 incompatibles.")
        normalized[key] = curve
    curves = normalized
    angles = sorted(curves)
    if len(angles) < 3:
        raise ValueError("Se requieren al menos tres curvas para una superficie biaxial cerrada.")
    gaps = [(angles[(i + 1) % len(angles)] - a) % 360 for i, a in enumerate(angles)]
    if max(gaps) >= 180 - 1e-8:
        raise ValueError("Cobertura angular incompleta; no se supone simetría de la sección.")
    counts = {len(curves[a]) for a in angles}
    if len(counts) != 1 or min(counts) < 3:
        raise ValueError("Las curvas deben tener igual número de estaciones y al menos tres puntos.")
    arrays = [np.asarray(curves[a], dtype=float) for a in angles]
    # La exportación recorre cada curva en el mismo sentido axial. No ordenar por M ni por |P|.
    for values in arrays:
        changes = np.diff(values[:, 0])
        if not (np.all(changes >= -1e-8) or np.all(changes <= 1e-8)):
            raise ValueError("Curva axial no monótona: se necesita una malla con conectividad explícita.")
        if values[0, 0] > values[-1, 0]:
            values[:] = values[::-1].copy()
    triangles = []
    for i, first in enumerate(arrays):
        second = arrays[(i + 1) % len(arrays)]
        for j in range(len(first) - 1):
            triangles.extend(((first[j], second[j], second[j + 1]), (first[j], second[j + 1], first[j + 1])))
    # Cerrar extremos planos, incluido el límite axial truncado de diseño.
    for end in (0, -1):
        ring = np.asarray([a[end] for a in arrays])
        if np.ptp(ring[:, 0]) > 1e-7 * max(1.0, np.max(np.abs(ring[:, 0]))):
            raise ValueError("Extremos axiales incompatibles entre curvas.")
        center = ring.mean(axis=0)
        triangles.extend((center, v, ring[(i + 1) % len(ring)]) for i, v in enumerate(ring))
    mesh = np.asarray(triangles)
    scales = np.max(np.abs(mesh), axis=(0, 1))
    if np.any(scales < 1e-12):
        raise ValueError("La superficie debe cubrir P y ambas direcciones de momento.")
    return originals, mesh, scales


def ray_hits(mesh, direction):
    """Parámetros t de intersección r=t*d; no cambia sentidos ni unidades."""
    a, b, c = mesh[:, 0], mesh[:, 1], mesh[:, 2]
    e1, e2 = b - a, c - a
    h = np.cross(np.broadcast_to(direction, e2.shape), e2)
    det = np.einsum("ij,ij->i", e1, h)
    valid = np.abs(det) > 1e-12
    inv = np.zeros_like(det)
    inv[valid] = 1.0 / det[valid]
    s = -a
    u = np.einsum("ij,ij->i", s, h) * inv
    q = np.cross(s, e1)
    v = np.einsum("j,ij->i", direction, q) * inv
    t = np.einsum("ij,ij->i", e2, q) * inv
    valid &= (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (t > 1e-10)
    return t[valid]


def slice_segments(mesh, axial):
    segments = []
    for tri in mesh:
        vertices = []
        for i, a in enumerate(tri):
            b = tri[(i + 1) % 3]
            da, db = a[0] - axial, b[0] - axial
            if abs(da) < 1e-9:
                vertices.append(a[1:])
            if da * db < 0:
                vertices.append((a + (b - a) * (-da / (db - da)))[1:])
        unique = []
        for vertex in vertices:
            if not any(np.linalg.norm(vertex - other) < 1e-9 for other in unique):
                unique.append(vertex)
        if len(unique) == 2:
            segments.append(unique)
        elif len(unique) == 3:
            segments.extend((unique[i], unique[(i + 1) % 3]) for i in range(3))
    return segments
