"""Contraste de consultas PMM con el mismo motor de compatibilidad utilizado por muros."""
import math
from axis.sections.surface import moment_capacity
from axis.sections.precision import mesh_accuracy


def control(name, ok, demand=None, capacity=None, unit="", note=""):
    return dict(name=name, ok=ok, demand=demand, capacity=capacity, unit=unit, note=note)


def verify_fiber_point(bundle, p, m2, m3, ratio, capacity):
    if bundle.get("error"):
        raise ValueError(bundle["error"])
    engine, cache = bundle["engine"], bundle["capacity_cache"]
    direction = round(math.atan2(m2, m3), 10)
    values = {}
    for ultimate, label in ((False, "nominal"), (True, "ultimate")):
        key = (p, direction, ultimate)
        if key not in cache:
            cache[key] = moment_capacity(engine, p, m2, m3, ultimate)
        values[label] = cache[key]
    checks, detail = mesh_accuracy(engine, bundle["surface"], {"P": p, "M2": m2, "M3": m3}, ratio,
                                  values["ultimate"], cache, bundle["surface_accuracy"], check=control)
    unknown = [check for check in checks if check["ok"] is not True]
    if unknown:
        raise ValueError("Precisión por fibras pendiente: " + "; ".join(check["name"] for check in unknown))
    return {"c_nominal_cm": values["nominal"].get("c_cm"),
            "normal_nominal_deg": values["nominal"].get("normal_angle_deg"),
            "nominal_capacity_tf_m": values["nominal"].get("moment_tf_m"), "checks": checks, "precision": detail}
