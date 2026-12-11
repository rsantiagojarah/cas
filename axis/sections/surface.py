"""Superficies nominal/última, consultas de capacidad y eje neutro asociado al axial."""

import math
import numpy as np
from scipy.optimize import brentq
from axis.sections.axial import axial_state
from axis.sections.backend import capacity_result


def generate_surface(engine, angles=24, stations=31, ultimate=False, **options):
    """API compatible: devuelve una malla refinada o rechaza una precisión no alcanzada."""
    from axis.sections.refinement import refine_surface

    result = refine_surface(engine, angles, stations, ultimate, **options)
    if not result["convergence"]["converged"]:
        raise ValueError("La superficie no alcanzó la tolerancia: " + result["convergence"]["reason"])
    return result["points"]


def moment_capacity(engine, axial, m2, m3, ultimate=False, angle_samples=24):
    if getattr(engine, "native", None) is not None:
        return capacity_result(engine.native.capacity(axial, m2, m3, ultimate, angle_samples))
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


def moment_capacities(engine, demands, angle_samples=24):
    """Capacidades por lotes, mismo orden y contrato; Rust paraleliza sin acceder a Python."""
    demands = list(demands)
    if getattr(engine, "native", None) is not None:
        return [capacity_result(value) for value in engine.native.capacities(demands, angle_samples)]
    return [moment_capacity(engine, *demand, angle_samples=angle_samples) for demand in demands]
