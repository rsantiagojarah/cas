"""Hipótesis de diseño de envolventes completas; nunca se atribuye simultaneidad física."""
from itertools import product
from axis.columnas.validation import key, number
from axis.columnas.limits import minimum_design_vectors


def station_key(row):
    try:
        return round(number(row.get("Station"), "Station", nonnegative=True), 9)
    except (ValueError, TypeError):
        return str(row.get("Station", ""))


def demand_key(row):
    return (*key(row), station_key(row), str(row.get("Output_Case", "")),
            str(row.get("Step_Type", "")).strip().upper(), str(row.get("Step_Number", "")))


def case_key(row):
    step = str(row.get("Step_Type", "")).strip().upper()
    return (*key(row), str(row.get("Output_Case", "")), "" if step in ("MAX", "MIN") else step,
            "" if step in ("MAX", "MIN") else str(row.get("Step_Number", "")))


def envelope_key(row):
    try:
        station = number(row.get("Station"), "Station")
    except (ValueError, TypeError):
        station = str(row.get("Station", ""))
    return (*key(row), station, str(row.get("Output_Case", "")))


def index_envelopes(rows):
    groups = {}
    for row in rows:
        groups.setdefault(envelope_key(row), []).append(row)
    return groups


def design_vectors(row, all_rows, *, groups=None):
    if str(row.get("Step_Type", "")).strip().upper() not in {"MAX", "MIN"}:
        vectors = [(number(row.get("P"), "P"), number(row.get("M2"), "M2"), number(row.get("M3"), "M3"))]
        adjusted = minimum_design_vectors(vectors, row)
        method = "simultánea" if adjusted == vectors else "hipótesis E.060 10.12.3.2; signo nulo: ambos sentidos"
        return adjusted, method
    group = groups.get(envelope_key(row), []) if groups is not None else [r for r in all_rows if envelope_key(r) == envelope_key(row)]
    maxima = [r for r in group if str(r.get("Step_Type", "")).strip().upper() == "MAX"]
    minima = [r for r in group if str(r.get("Step_Type", "")).strip().upper() == "MIN"]
    if len(maxima) != 1 or len(minima) != 1:
        raise ValueError("Envolvente Max/Min incompleta o duplicada para esta estación.")
    intervals = []
    for name in ("P", "M2", "M3"):
        lo, hi = number(minima[0].get(name), name), number(maxima[0].get(name), name)
        if lo > hi:
            raise ValueError(f"Extremos invertidos de {name}.")
        intervals.append(sorted({lo, hi}))
    coefficients = dict(row)
    for name in ("Min_Ecc_M2_m", "Min_Ecc_M3_m"):
        coefficients[name] = max(number(r.get(name, 0), name, nonnegative=True) for r in group)
    vectors = minimum_design_vectors(list(product(*intervals)), coefficients)
    return vectors, "cota rectangular de diseño Max/Min; no simultaneidad física; mínimos E.060 si corresponden"
