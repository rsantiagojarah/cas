"""Subcombinaciones de diseño Max/Min; conserva las fuerzas originales de ETABS.

CSI: las fuerzas espectrales sin correspondencia se diseñan por permutaciones de
sus extremos. Son vectores de diseño, no respuestas físicas simultáneas.
"""

from copy import deepcopy
from itertools import product
import math

from axis.muros.plate_status import status

COMPONENTS = ("P", "M2", "M3", "V2", "V3")


def design_vectors(force, bounds):
    if not bounds or not bounds.get("complete"):
        raise ValueError("Faltan extremos Max/Min completos para generar subcombinaciones de diseño.")
    values = []
    for key in COMPONENTS:
        low, high = bounds["ranges"][key]
        if not all(math.isfinite(value) for value in (low, high)) or low > high:
            raise ValueError("Extremos de diseño inválidos.")
        # No eliminar signos ni reducir el intervalo por tolerancias relativas.
        values.append((low,) if low == high else (low, high))
    return [{**force, **dict(zip(COMPONENTS, vector)), "Step Type": "", "design_envelope": True}
            for vector in product(*values)]


def governing_control(controls):
    rank = {"CUMPLE": 0, "SIN VERIFICAR": 1, "NO CUMPLE": 2}

    def severity(item):
        demand, capacity = item.get("demand"), item.get("capacity")
        numeric = isinstance(demand, (int, float)) and isinstance(capacity, (int, float))
        ratio = abs(demand / capacity) if numeric and capacity else 0
        return rank[item["state"]], ratio, abs(demand) if isinstance(demand, (int, float)) else 0

    return deepcopy(max(controls, key=severity))


def evaluate_design_envelope(engine, force, settings, surface, cache, accuracy, bounds, evaluator):
    vectors = design_vectors(force, bounds)
    # Cortante: ambos signos producen el mismo |V|; basta el extremo de mayor magnitud.
    vectors = [v for v in vectors if all(v[key] == max(bounds["ranges"][key], key=abs) for key in ("V2", "V3"))]
    evaluations = [evaluator(engine, vector, settings, surface, cache, accuracy) for vector in vectors]

    def severity(row):
        ratio = row.get("radial_ratio")
        failed = any(c["name"] == "Interacción PMM" and c["state"] == "NO CUMPLE" for c in row["checks"])
        return (math.inf if failed and ratio is None else ratio or 0)

    governing = max(evaluations, key=severity)
    result = deepcopy(governing)
    result["force"], result["design_force"] = dict(force), dict(governing["force"])
    names = dict.fromkeys(c["name"] for row in evaluations for c in row["checks"])
    result["checks"] = [governing_control([c for row in evaluations for c in row["checks"] if c["name"] == name]) for name in names]
    result["state"] = status(result["checks"])
    result["envelope_design"] = dict(method="Permutaciones de extremos ETABS para diseño", bounds=bounds,
                                     evaluations=len(evaluations), simultaneous=False)
    result["design_cases"] = evaluations
    boundaries = [r for r in evaluations if r.get("boundary")]
    if boundaries:
        boundary = max(boundaries, key=lambda r: r["boundary"].get("required_length_cm") or 0)
        result["boundary"] = deepcopy(boundary["boundary"])
        result["boundary"]["requires"] = any(r["boundary"].get("requires") for r in boundaries)
        result["boundary"]["sigma_compression_kg_cm2"] = max(r["boundary"].get("sigma_compression_kg_cm2", 0) for r in boundaries)
    cracking = [r for r in evaluations if r.get("cracking")]
    if cracking:
        result["cracking"] = deepcopy(max(cracking, key=lambda r: r["cracking"]["Mcr_tf_m"])["cracking"])
    result["webs"] = []
    axes = dict.fromkeys(w["axis"] for row in evaluations for w in row.get("webs", []))
    for axis in axes:
        rows = [(r, w) for r in evaluations for w in r.get("webs", []) if w["axis"] == axis]
        row, web = max(rows, key=lambda pair: pair[1].get("rho_h_required") or 0)
        detail = deepcopy(web)
        detail["design_force"] = dict(row["force"])
        for field in ("rho_v_required", "rho_v_adopted", "As_v_required_cm2_per_m", "As_v_cm2_per_m"):
            values = [w[field] for r, w in rows if w.get(field) is not None]
            detail[field] = max(values) if values else None
        result["webs"].append(detail)
    return result
