"""Compatibilidad a axial constante; conserva unidades y extremos físicos."""

import math
import numpy as np
from scipy.optimize import brentq
from axis.sections.backend import state_result


def axial_state(engine, axial, angle, ultimate=False, c_guess=None):
    if getattr(engine, "native", None) is not None:
        return state_result(engine.native.axial(axial, angle, ultimate, c_guess))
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

    evaluated = {}

    def residual(log_c):
        if log_c not in evaluated:
            evaluated[log_c] = engine.state(math.exp(log_c), angle, ultimate)["vector"][0] - axial
        return evaluated[log_c]

    minimum, maximum = math.log(depth * 1e-8), math.log(depth * 1e5)
    lower, upper = minimum, maximum
    if c_guess is not None and math.isfinite(c_guess) and c_guess > 0:
        center, width = math.log(c_guess), 0.02
        while True:
            lower, upper = max(minimum, center - width), min(maximum, center + width)
            if residual(lower) * residual(upper) <= 0 or (lower == minimum and upper == maximum):
                break
            width *= 2
    c = math.exp(brentq(residual, lower, upper, xtol=1e-11))
    return engine.state(c, angle, ultimate)
