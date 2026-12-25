"""Eje neutro a la demanda mediante equilibrio no lineal; distinto de c en resistencia."""

import math
import numpy as np
from scipy.optimize import least_squares


def solve_load(engine, demand):
    target = np.asarray(demand, dtype=float)
    length = float(np.linalg.norm(np.ptp(engine.vertices, axis=0)))
    base = np.column_stack((np.ones(len(engine.centroids)), engine.centroids / length))
    bars = np.column_stack((np.ones(len(engine.positions)), engine.positions / length))
    ec = 15000 * math.sqrt(engine.section.fc)
    scale = np.array([max(engine.p0, 1), max(engine.p0 * length / 100, 1), max(engine.p0 * length / 100, 1)])

    def response(q):
        strain = 0.003 * (base @ q)
        ratio = np.clip(strain / 0.002, 0, 1)
        concrete = 0.85 * engine.section.fc * (2 * ratio - ratio**2) * engine.fiber_areas
        bar_strain = 0.003 * (bars @ q)
        displaced = np.clip(bar_strain / 0.002, 0, 1)
        steel = (
            np.clip(engine.section.es * bar_strain, -engine.section.fy, engine.section.fy)
            - 0.85 * engine.section.fc * (2 * displaced - displaced**2)
        ) * engine.areas
        axial = concrete.sum() + steel.sum()
        first = (concrete[:, None] * engine.centroids).sum(axis=0) + (steel[:, None] * engine.positions).sum(axis=0)
        return np.array([-axial / 1000, -first[1] / 100000, first[0] / 100000])

    stiffness = ec * np.array([engine.properties["area_cm2"], 1, 1])
    q = np.zeros(3)
    q[0] = -target[0] * 1000 / stiffness[0] / 0.003
    q[1:] = np.linalg.solve(engine.properties["inertia_cm4"] * ec, [target[2] * 100000, -target[1] * 100000]) * length / 0.003
    fit = least_squares(lambda value: (response(value) - target) / scale, q, max_nfev=250, xtol=1e-11, ftol=1e-11, gtol=1e-11)
    residual = float(np.linalg.norm((response(fit.x) - target) / scale))
    q = fit.x
    maximum = float((0.003 * (np.column_stack((np.ones(len(engine.vertices)), engine.vertices / length)) @ q)).max())
    if not fit.success or residual > 1e-6 or maximum > 0.003 * (1 + 1e-5):
        return {"evaluated": False, "residual": residual, "reason": "Sin equilibrio admisible a la demanda antes de epsilon_c=0.003."}
    gradient = q[1:] / length
    norm = float(np.linalg.norm(gradient))
    if norm < 1e-12:
        return {"evaluated": True, "c_cm": None, "reason": "Deformación uniforme: no existe un eje neutro finito.", "residual": residual}
    normal = gradient / norm
    edge = float((engine.vertices @ normal).max())
    return {
        "evaluated": True,
        "c_cm": float(edge + q[0] / norm),
        "normal_angle_deg": math.degrees(math.atan2(normal[1], normal[0])) % 360,
        "plane": [float(normal[0]), float(normal[1]), float(q[0] / norm)],
        "origin_cm": engine.center.tolist(),
        "epsilon_max": maximum,
        "residual": residual,
        "constitutive": "parabola_plateau_0.85fc_0.002",
    }
