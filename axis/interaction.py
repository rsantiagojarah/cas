"""Consultas vectoriales a superficies PMM exportadas de ETABS/SAP2000."""

from __future__ import annotations

import math
import numpy as np
from axis.interaction_mesh import build_mesh, ray_hits, slice_segments
from axis.sections.backend import native_module


def transform_demand(p, m2, m3, rotation_deg=0.0, d2_m=0.0, d3_m=0.0):
    """Traslada M'=M-r×F y gira la base local 2/3, conservando los signos CSI."""
    if not all(math.isfinite(v) for v in (p, m2, m3, rotation_deg, d2_m, d3_m)):
        raise ValueError("La demanda y la transformación deben ser finitas.")
    m2, m3 = m2 - d3_m * p, m3 + d2_m * p
    angle = math.radians(rotation_deg)
    c, s = math.cos(angle), math.sin(angle)
    return p, c * m2 + s * m3, -s * m2 + c * m3


class InteractionSurface:
    """P conserva el signo exportado; M2/M3 conservan sus ejes locales.

    angle de entrada identifica curvas de eje neutro, no la dirección de M.
    El ángulo consultado es atan2(M2, M3). No se gira ni refleja la sección.
    """

    def __init__(self, points: list[dict], *, backend=None):
        self.points, self._mesh, self._scales = build_mesh(points)
        self._scaled = self._mesh / self._scales
        module = native_module(backend)
        self._native = module.NativeSurface(self._mesh.tolist(), self._scales.tolist()) if module is not None else None
        self._bounds = (float(self._mesh[:, :, 0].min()), float(self._mesh[:, :, 0].max()))
        self._moment_sections = {}

    def p_bounds(self):
        return self._bounds

    def pu_en_rango(self, pu, tol=1e-4):
        lo, hi = self.p_bounds()
        return math.isfinite(pu) and lo - tol <= pu <= hi + tol

    def moment_capacity_range(self, p_low, p_high, angle=0.0):
        """Máximo Mn en un intervalo P, sobre el plano de flexión solicitado.

        Intersecta y recorta la malla triangular: incluye máximos interiores del
        intervalo axial y ambos extremos, sin muestrear ni regenerar fibras.
        """
        if not all(math.isfinite(value) for value in (p_low, p_high, angle)) or p_low > p_high:
            raise ValueError("Intervalo axial o dirección inválidos.")
        if not self.pu_en_rango(p_low, tol=0) or not self.pu_en_rango(p_high, tol=0):
            raise ValueError("El rango axial excede el dominio nominal de la sección.")
        direction = angle % 360
        if direction not in self._moment_sections:
            theta = math.radians(direction)
            projected = np.empty_like(self._mesh)
            projected[:, :, 0] = self._mesh[:, :, 1]*math.cos(theta) - self._mesh[:, :, 2]*math.sin(theta)
            projected[:, :, 1] = self._mesh[:, :, 0]
            projected[:, :, 2] = self._mesh[:, :, 1]*math.sin(theta) + self._mesh[:, :, 2]*math.cos(theta)
            self._moment_sections[direction] = slice_segments(projected, 0)
        candidates = []
        for a, b in self._moment_sections[direction]:
            if p_low <= a[0] <= p_high:
                candidates.append(a)
            if p_low <= b[0] <= p_high:
                candidates.append(b)
            for boundary in (p_low, p_high):
                if min(a[0], b[0]) <= boundary <= max(a[0], b[0]) and abs(b[0]-a[0]) > 1e-12:
                    candidates.append(a + (b-a)*(boundary-a[0])/(b[0]-a[0]))
        candidates = [point for point in candidates if point[1] >= -1e-8]
        if not candidates:
            raise ValueError("Sin capacidad en el intervalo y sentido solicitados.")
        axial, moment = max(candidates, key=lambda point: point[1])
        return dict(p=float(axial), moment=max(0.0, float(moment)), angle=angle)

    def moment_component_range(self, p_low, p_high, angle=0.0):
        """Máxima componente de momento en el intervalo P, incluyendo estados biaxiales.

        Es una envolvente conservadora para diseño por capacidad de secciones
        asimétricas: no impone que el momento ortogonal sea cero.
        """
        if not all(math.isfinite(value) for value in (p_low, p_high, angle)) or p_low > p_high:
            raise ValueError("Intervalo axial o dirección inválidos.")
        if not self.pu_en_rango(p_low, tol=0) or not self.pu_en_rango(p_high, tol=0):
            raise ValueError("El rango axial excede el dominio nominal de la sección.")
        vertices = self._mesh.reshape(-1, 3)
        candidates = [vertices[(vertices[:, 0] >= p_low) & (vertices[:, 0] <= p_high)]]
        a = self._mesh[:, (0, 1, 2), :].reshape(-1, 3)
        b = self._mesh[:, (1, 2, 0), :].reshape(-1, 3)
        delta = b[:, 0]-a[:, 0]
        for axial in (p_low, p_high):
            crosses = (np.minimum(a[:, 0], b[:, 0]) <= axial) & (np.maximum(a[:, 0], b[:, 0]) >= axial)
            crosses &= np.abs(delta) > 1e-12
            fraction = (axial-a[crosses, 0])/delta[crosses]
            candidates.append(a[crosses] + fraction[:, None]*(b[crosses]-a[crosses]))
        candidates = np.concatenate(candidates)
        if not len(candidates):
            raise ValueError("Sin estados nominales en el intervalo axial.")
        theta = math.radians(angle)
        projections = candidates[:, 1]*math.sin(theta) + candidates[:, 2]*math.cos(theta)
        index = int(np.argmax(projections))
        if projections[index] < -1e-8:
            raise ValueError("Sin resistencia en el sentido solicitado.")
        point = candidates[index]
        return dict(p=float(point[0]), m2=float(point[1]), m3=float(point[2]),
                    moment=max(0.0, float(projections[index])), angle=angle)

    def demand_ratio(self, pu, m2, m3):
        """D/C radial 3D; incluye carga axial aunque ambos momentos sean cero."""
        if self._native is not None:
            return self._native.ratio(pu, m2, m3)
        demand = np.asarray([pu, m2, m3], dtype=float)
        if not np.isfinite(demand).all():
            raise ValueError("Demanda PMM no finita.")
        if not self.pu_en_rango(pu):
            return math.inf
        if not demand.any():
            return 0.0
        hits = ray_hits(self._scaled, demand / self._scales)
        if not len(hits):
            raise ValueError("No se encontró intersección: comprobación indeterminada.")
        return float(1.0 / hits.min())

    def get_moment_nominal(self, pu, angle=0.0, *, clamp_p=False):
        """Momento sobre un corte P constante, intersectado con la dirección pedida.

        clamp_p se conserva para detectar llamadas antiguas: nunca permite reemplazar P.
        """
        if self._native is not None:
            return self._native.capacity(pu, angle)
        if not math.isfinite(pu) or not math.isfinite(angle):
            raise ValueError("P y dirección deben ser finitos.")
        if not self.pu_en_rango(pu, tol=0):
            raise ValueError("Carga axial fuera del dominio de la superficie; no se recorta.")
        radians = math.radians(angle)
        direction = np.asarray([math.sin(radians), math.cos(radians)])
        hits = []
        for a, b in slice_segments(self._mesh, pu):
            edge = b - a
            matrix = np.column_stack((direction, -edge))
            if abs(np.linalg.det(matrix)) < 1e-12:
                for endpoint in (a, b):
                    if abs(np.cross(direction, endpoint)) < 1e-9:
                        hits.append(float(np.dot(endpoint, direction)))
                continue
            distance, fraction = np.linalg.solve(matrix, a)
            if distance >= -1e-9 and -1e-9 <= fraction <= 1 + 1e-9:
                hits.append(max(0.0, float(distance)))
        if not hits:
            # Un extremo axial puede ser un único punto.
            vertices = self._mesh.reshape(-1, 3)
            if any(abs(v[0] - pu) < 1e-9 and np.linalg.norm(v[1:]) < 1e-9 for v in vertices):
                return 0.0
            raise ValueError("Dirección no cubierta por el corte de la superficie.")
        return max(hits)
