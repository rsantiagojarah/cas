"""Cotas escalares de Max/Min; nunca construye una demanda PMM simultánea."""

import math

COMPONENTS = ("P", "V2", "V3", "T", "M2", "M3")


def independent_bounds(force, records, reference):
    if str(force.get("Step Type", "")).lower() not in ("max", "min"):
        return None
    group = [row for row in records if all(row.get(key) == force.get(key) for key in ("Output Case", "Location", "Step Number"))]
    maxima = [row for row in group if str(row.get("Step Type", "")).lower() == "max"]
    minima = [row for row in group if str(row.get("Step Type", "")).lower() == "min"]
    complete = len(maxima) == len(minima) == 1
    if not complete:
        return dict(complete=False, method="Extremos independientes incompletos", ranges={}, source_rows=group)
    ranges = {key: [float(minima[0][key]), float(maxima[0][key])] for key in COMPONENTS}
    if any(low > high + 1e-10 for low, high in ranges.values()):
        return dict(complete=False, method="Extremos Max/Min inconsistentes", ranges={}, source_rows=group)
    angle = math.radians(float(reference["rotation_deg"]))
    c, s = math.cos(angle), math.sin(angle)
    d2, d3 = float(reference["d2_m"]), float(reference["d3_m"])
    coefficients = dict(
        P={"P": 1}, V2={"V2": c, "V3": s}, V3={"V2": -s, "V3": c}, T={"T": 1, "V2": d3, "V3": -d2},
        M2={"M2": c, "M3": s, "P": -c * d3 + s * d2},
        M3={"M2": -s, "M3": c, "P": s * d3 + c * d2},
    )
    transformed = {}
    for key, weights in coefficients.items():
        low = sum(min(weight * value for value in ranges[component]) for component, weight in weights.items())
        high = sum(max(weight * value for value in ranges[component]) for component, weight in weights.items())
        transformed[key] = [low, high]
    return dict(complete=True, method="Cotas independientes transformadas por intervalos; no son un vector PMM",
                ranges=transformed, source_rows=group)


def scalar_force(force, bounds):
    """Peor tracción para Vc/junta y mayor cortante absoluto; solo verificaciones escalares."""
    if bounds is None:
        return dict(force)
    if not bounds.get("complete"):
        return None
    ranges = bounds["ranges"]
    return {**force, "P": ranges["P"][1], **{key: max(abs(value) for value in ranges[key]) for key in ("V2", "V3")}}
