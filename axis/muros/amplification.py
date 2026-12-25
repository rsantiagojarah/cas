"""Amplificación por capacidad con referencia explícita y altura crítica física."""

import math
from axis.muros.coordinates import transform_demand


def critical_height(forces, floors, lm_cm):
    ordered = sorted(floors, key=lambda f: int(f["piso"]))
    names = {str(f.get("Story", "")): int(f["piso"]) for f in ordered}
    base = int(ordered[0]["piso"])
    height = max(lm_cm / 100, sum(float(f["hm"]) for f in ordered[:2]) / 100)
    for row in forces:
        if names.get(str(row["Story"])) == base and abs(float(row["V2"])) > 1e-12:
            height = max(height, abs(float(row["M3"])) / (4 * abs(float(row["V2"]))))
    return height


def capacity_factor(force, surface, transform, R, active=True):
    if not math.isfinite(R) or R < 1:
        raise ValueError("R debe ser finito y al menos uno.")
    if not active:
        return 1.0, None, True
    if surface is None:
        return 1.0, None, False
    try:
        pu, m2, m3 = transform_demand(*(float(force[k]) for k in ("P", "M2", "M3")), **transform)
        nominal = surface.get_moment_nominal(pu, math.degrees(math.atan2(m2, m3)))
        magnitude = math.hypot(m2, m3)
        return (max(1.0, min(nominal / magnitude, R)) if magnitude else R), nominal, True
    except ValueError:
        return 1.0, None, False
