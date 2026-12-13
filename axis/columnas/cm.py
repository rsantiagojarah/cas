"""Comandos y cálculos extraídos por responsabilidad; contratos públicos conservados."""

from __future__ import annotations
import math
from typing import Optional
from axis.interaction import InteractionSurface
from axis.columnas.demands import case_key


def compute_case_cm(esfuerzos, segundo_orden):
    groups = {}
    for row in esfuerzos:
        groups.setdefault(case_key(row), []).append(row)
    result = []
    for identity, rows in groups.items():
        for calculated in compute_cm(rows, segundo_orden):
            calculated.update(Output_Case=identity[2], Step_Type=identity[3], Step_Number=identity[4])
            result.append(calculated)
    return result


def compute_cm(
    esfuerzos: list[dict],
    segundo_orden: list[dict],
) -> list[dict]:
    """
    Calcula Cm = 0.6 + 0.4*(M1/M2), limitado [0.4, 1.0].
    Si se ignora 2do orden -> Cm = 1.0.
    """
    ignorar_map = {}
    for r in segundo_orden:
        key = (r["Story"], r["Unique_Name"], r["Direction"])
        ignorar_map[key] = r.get("Ignorar_2do_Orden", "No") == "Si"

    unique_names = sorted({(r["Story"], r["Unique_Name"]) for r in esfuerzos})
    results = []

    for story, un in unique_names:
        rows = [r for r in esfuerzos if r.get("Unique_Name") == un and r.get("Story") == story]
        if not rows:
            continue
        story = rows[0].get("Story", "")

        m1_x, m2_x, cm_x = _calc_cm_max(rows, "M3")
        m1_y, m2_y, cm_y = _calc_cm_max(rows, "M2")

        if ignorar_map.get((story, un, "X"), False):
            cm_x = 1.0
        if ignorar_map.get((story, un, "Y"), False):
            cm_y = 1.0

        results.append(
            {
                "Story": story,
                "Unique_Name": un,
                "M1_X": m1_x or 0.0,
                "M2_X": m2_x or 0.0,
                "Cm_X": round(cm_x or 1.0, 4),
                "M1_Y": m1_y or 0.0,
                "M2_Y": m2_y or 0.0,
                "Cm_Y": round(cm_y or 1.0, 4),
            }
        )

    return results


def _calc_cm_max(
    rows: list[dict],
    col_m: str,
) -> tuple[Optional[float], Optional[float], Optional[float]]:
    """Calcula Cm máximo entre combinaciones."""
    valid = []
    for r in rows:
        try:
            station = float(r.get("Station", 0))
            moment = float(r.get(col_m, 0))
            if math.isfinite(station) and math.isfinite(moment):
                valid.append((station, moment, r))
        except (ValueError, TypeError):
            continue

    if any(str(row.get("Step_Type", "")).upper() in {"MAX", "MIN"} for row in rows):
        largest = max((abs(value[1]) for value in valid), default=0)
        return largest, largest, 1.0
    if not valid:
        return None, None, None

    stations = [v[0] for v in valid]
    s_min, s_max = min(stations), max(stations)
    extremes = [v for v in valid if v[0] == s_min or v[0] == s_max]

    if not extremes:
        return None, None, None

    combos = {}
    for s, m, r in extremes:
        oc = r.get("Output_Case", r.get("Output Case", ""))
        st = r.get("Step_Type", r.get("Step Type", ""))
        key = f"{oc}|{st}"
        combos.setdefault(key, []).append(m)

    best_cm = -math.inf
    m1_final, m2_final = None, None

    for key, moments in combos.items():
        if not moments:
            continue
        abs_m = [abs(m) for m in moments]
        idx_min = abs_m.index(min(abs_m))
        idx_max = abs_m.index(max(abs_m))
        m1, m2 = moments[idx_min], moments[idx_max]

        if abs(m2) > 1e-10:
            cm = max(0.4, min(1.0, 0.6 + 0.4 * (m1 / m2)))
        else:
            cm = 1.0  # Con extremos nulos no existe M1/M2; el mínimo de 10.12.3.2 usa Cm=1.

        if cm > best_cm:
            best_cm = cm
            m1_final, m2_final = m1, m2

    return m1_final, m2_final, best_cm if best_cm > -math.inf else None
