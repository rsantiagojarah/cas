"""Superficies nominal/última, consultas de capacidad y eje neutro asociado al axial."""

import math
import numpy as np
from scipy.optimize import brentq
from axis.interaction import InteractionSurface


def axial_state(engine, axial, angle, ultimate=False):
    lower, upper = (-engine.axial_cap, 0.90 * engine.pt) if ultimate else (-engine.p0, engine.pt)
    tolerance = 1e-9 * max(engine.p0, engine.pt)
    if not math.isfinite(axial) or axial < lower - tolerance or axial > upper + tolerance:
        raise ValueError("Axial fuera del dominio de capacidad; no se recorta al diagrama.")
    if abs(axial - upper) <= tolerance or (not ultimate and abs(axial - lower) <= tolerance):
        compression = axial < 0
        return {
            "vector": engine.uniform(compression, ultimate),
            "c_cm": None,
            "normal_angle_deg": math.degrees(angle) % 360,
            "phi": 0.70 if compression else 0.90,
        }
    depth = max(1, float(np.ptp(engine.vertices @ np.array([math.cos(angle), math.sin(angle)]))))

    def residual(log_c):
        return engine.state(math.exp(log_c), angle, ultimate)["vector"][0] - axial

    c = math.exp(brentq(residual, math.log(depth * 1e-8), math.log(depth * 1e5), xtol=1e-11))
    return engine.state(c, angle, ultimate)


def generate_surface(engine, angles=24, stations=31, ultimate=False):
    if not isinstance(angles, int) or angles < 12 or angles > 360 or not isinstance(stations, int) or not 15 <= stations <= 401:
        raise ValueError("Use 12..360 ángulos y 15..401 estaciones axiales.")
    lower, upper = (-engine.axial_cap, 0.90 * engine.pt) if ultimate else (-engine.p0, engine.pt)
    axial_values = sorted(set([*np.linspace(lower, upper, stations), 0.0]))
    points = []
    for angle in np.linspace(0, 2 * math.pi, angles, endpoint=False):
        for axial in axial_values:
            state = axial_state(engine, axial, angle, ultimate)
            p, m2, m3 = state["vector"]
            points.append(
                {"angle": math.degrees(angle), "p": float(p), "m2": float(m2), "m3": float(m3), "c_cm": state["c_cm"], "phi": state["phi"]}
            )
    InteractionSurface(points)  # Also validates closure and compatible axial stations.
    return points


def moment_capacity(engine, axial, m2, m3, ultimate=False, angle_samples=24):
    direction = np.array([m2, m3], dtype=float)
    magnitude = np.linalg.norm(direction)
    if magnitude <= 1e-10:
        return {
            "c_cm": None,
            "normal_angle_deg": None,
            "moment_tf_m": None,
            "reason": "Carga axial sin dirección de flexión; c finito no es único.",
        }
    direction /= magnitude

    def cross(angle):
        vector = axial_state(engine, axial, angle, ultimate)["vector"][1:]
        return vector[0] * direction[1] - vector[1] * direction[0]

    angles = np.linspace(0, 2 * math.pi, angle_samples + 1)
    values = [cross(angle) for angle in angles]
    solutions = []
    for i in range(len(angles) - 1):
        if abs(values[i]) < 1e-9:
            angle = angles[i]
        elif values[i] * values[i + 1] < 0:
            angle = brentq(cross, angles[i], angles[i + 1], xtol=1e-9)
        else:
            continue
        state = axial_state(engine, axial, angle, ultimate)
        capacity = float(state["vector"][1:] @ direction)
        if capacity > 0:
            solutions.append(
                {"c_cm": state["c_cm"], "normal_angle_deg": state["normal_angle_deg"], "moment_tf_m": capacity, "phi": state["phi"]}
            )
    if not solutions:
        raise ValueError("Sin solución compatible para el axial y la dirección de ambos momentos.")
    return min(solutions, key=lambda value: value["moment_tf_m"])
