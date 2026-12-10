"""Precisión en cada demanda: contrasta la malla con compatibilidad fuera de sus nodos."""

import math
from axis.sections.surface import moment_capacity
from axis.muros.plate_webs import check


def mesh_accuracy(engine, surface, force, ratio, design_capacity, cache, metadata):
    checks, detail = [], {}
    if metadata is None:
        return [check("Convergencia de superficie", None, note="Falta el registro de precisión de la malla.")], detail
    converged = all(metadata.get(kind, {}).get("converged", False) for kind in ("nominal", "ultimate"))
    tolerance = min(metadata.get(kind, {}).get("tolerance", 0.01) for kind in ("nominal", "ultimate"))
    errors = [metadata.get(kind, {}).get("estimated_relative_error") for kind in ("nominal", "ultimate")]
    error = max(value if value is not None else math.inf for value in errors)
    checks.append(
        check(
            "Convergencia de superficie",
            True if converged else None,
            error if math.isfinite(error) else None,
            tolerance,
            note="Sondas angulares, axiales y de facetas; no se aprueba una malla sin convergencia.",
        )
    )
    p, m2, m3 = (float(force[k]) for k in ("P", "M2", "M3"))
    magnitude = math.hypot(m2, m3)
    capacity = design_capacity.get("moment_tf_m")
    if magnitude < 1e-10 or capacity is None or capacity <= 1e-12:
        return checks, detail
    direction = math.degrees(math.atan2(m2, m3))
    sampled = surface.get_moment_nominal(p, direction)
    error = abs(sampled - capacity) / capacity
    detail.update(moment_at_p_tf_m=sampled, relative_error_at_p=error)
    checks.append(check("Precisión de capacidad a P constante", True if error <= tolerance else None, error, tolerance))
    if math.isfinite(ratio) and ratio > 1e-12:
        factor = 1 / ratio
        axial = p * factor
        key = (axial, round(math.atan2(m2, m3), 10), True)
        if key not in cache:
            cache[key] = moment_capacity(engine, axial, m2, m3, True)
        boundary_capacity = cache[key].get("moment_tf_m")
        if boundary_capacity is not None and boundary_capacity > 1e-12:
            boundary_moment = magnitude * factor
            if abs(axial + engine.axial_cap) < 1e-7 * max(1, engine.axial_cap):
                boundary_error = max(0.0, boundary_moment / boundary_capacity - 1)
            else:
                boundary_error = abs(boundary_moment / boundary_capacity - 1)
            detail["relative_error_radial_boundary"] = boundary_error
            checks.append(
                check("Precisión de intersección radial PMM", True if boundary_error <= tolerance else None, boundary_error, tolerance)
            )
    return checks, detail
