"""Resistencia por compatibilidad, E.060 Whitney, estribos; P<0 compresión ETABS."""

import math
import numpy as np
from axis.sections.models import beta1, reduction
from axis.sections.geometry import properties, vertices
from axis.sections.mesh import mesh, concrete_integrals, circular_integrals
from axis.sections.backend import create_native, state_result


class FiberSection:
    def __init__(self, section, fiber_size_cm=10.0, *, backend=None):
        self.section = section
        self.properties = properties(section)
        self.center = self.properties["centroid_cm"]
        self.vertices = vertices(section) - self.center
        self.positions = np.array([(b.x, b.y) for b in section.bars]) - self.center
        self.areas = np.array([b.area for b in section.bars])
        self.radii = np.array([b.diameter / 2 for b in section.bars])
        triangles, self.fiber_areas, centroids = mesh(section, fiber_size_cm)
        self.triangles = triangles - self.center
        self.centroids = centroids - self.center
        self.beta = beta1(section.fc)
        self.p0 = (0.85 * section.fc * (self.properties["area_cm2"] - self.areas.sum()) + section.fy * self.areas.sum()) / 1000
        self.pt = section.fy * self.areas.sum() / 1000
        self.axial_cap = 0.8 * 0.70 * self.p0
        self._balanced = {}
        self.native = create_native(self, backend)
        self.backend = "rust" if self.native is not None else "python"

    def nominal(self, c, angle):
        if self.native is not None:
            vector, tension = self.native.nominal(c, angle)
            return np.asarray(vector), tension
        if not math.isfinite(c) or c <= 0 or not math.isfinite(angle):
            raise ValueError("c debe ser positivo y el ángulo finito.")
        normal = np.array([math.cos(angle), math.sin(angle)])
        edge = float((self.vertices @ normal).max())
        strain = 0.003 * (1 - (edge - self.positions @ normal) / c)
        steel = np.clip(self.section.es * strain, -self.section.fy, self.section.fy) * self.areas
        level = edge - self.beta * c
        concrete = concrete_integrals(self.triangles, self.fiber_areas, self.centroids, normal, level)
        concrete -= circular_integrals(self.positions, self.radii, normal, level)
        axial = 0.85 * self.section.fc * concrete[0] + steel.sum()
        first = 0.85 * self.section.fc * concrete[1:] + (steel[:, None] * self.positions).sum(axis=0)
        return np.array([-axial / 1000, -first[1] / 100000, first[0] / 100000]), float(max(0, -strain.min()))

    def balanced(self, angle):
        key = round(angle % (2 * math.pi), 9)
        if key not in self._balanced:
            normal = np.array([math.cos(angle), math.sin(angle)])
            depth = float((self.vertices @ normal).max() - (self.positions @ normal).min())
            c = 0.003 * depth / (0.003 + self.section.fy / self.section.es)
            self._balanced[key] = -self.nominal(c, angle)[0][0] * 1000
        return self._balanced[key]

    def state(self, c, angle, ultimate=False):
        if self.native is not None:
            return state_result(self.native.state(c, angle, ultimate))
        value, tensile_strain = self.nominal(c, angle)
        phi = reduction(-value[0] * 1000, self.balanced(angle), self.section.fc, self.properties["area_cm2"])
        return {
            "vector": value * phi if ultimate else value,
            "nominal": value,
            "phi": phi,
            "c_cm": float(c),
            "normal_angle_deg": math.degrees(angle) % 360,
            "epsilon_t": tensile_strain,
        }

    def uniform(self, compression, ultimate=False):
        force = self.areas * (self.section.fy if compression else -self.section.fy)
        if compression:
            first = ((force - 0.85 * self.section.fc * self.areas)[:, None] * self.positions).sum(axis=0)
            p = -self.p0
        else:
            first = (force[:, None] * self.positions).sum(axis=0)
            p = self.pt
        value = np.array([p, -first[1] / 100000, first[0] / 100000])
        return value * (0.70 if compression else 0.90) if ultimate else value
