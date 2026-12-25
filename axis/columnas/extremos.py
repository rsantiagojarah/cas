"""Comandos y cálculos extraídos por responsabilidad; contratos públicos conservados."""

from __future__ import annotations
import math
from typing import Optional
from axis.interaction import InteractionSurface


def compute_slenderness(
    esfuerzos: list[dict],
    alturas: list[dict],
) -> list[dict]:
    """Calcula M1, M2 y curvatura por columna."""
    unique_names = sorted({(r["Story"], r["Unique_Name"]) for r in esfuerzos})
    results = []

    for story, un in unique_names:
        rows = [r for r in esfuerzos if r.get("Unique_Name") == un and r.get("Story") == story]
        if not rows:
            continue
        story = rows[0].get("Story", "")
        m1_x, m2_x, curv_x = _calc_extreme_moments(rows, "M3")
        m1_y, m2_y, curv_y = _calc_extreme_moments(rows, "M2")

        results.append(
            {
                "Story": story,
                "Unique_Name": un,
                "M1_X": m1_x if m1_x is not None else 0.0,
                "M2_X": m2_x if m2_x is not None else 0.0,
                "M1_Y": m1_y if m1_y is not None else 0.0,
                "M2_Y": m2_y if m2_y is not None else 0.0,
                "Curvatura_X": curv_x,
                "Curvatura_Y": curv_y,
            }
        )

    return results


def _calc_extreme_moments(
    rows: list[dict],
    col_m: str,
) -> tuple[Optional[float], Optional[float], str]:
    """
    Calcula M1/M2 para la combinación crítica (34 - 12*M1/M2 mínimo).
    Igual que Diseño_Columnas: solo stations extremas (mín y máx), M1 = menor |M| con signo,
    M2 = mayor |M| con signo; curvatura según la combinación crítica.
    """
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
        # Cota segura para el criterio de ignorar esbeltez; no se inventa una curvatura simultánea.
        largest = max((abs(value[1]) for value in valid), default=0)
        return largest, largest, "Envolvente: límite conservador"
    if not valid:
        return None, None, "N/A"

    stations = [v[0] for v in valid]
    s_min, s_max = min(stations), max(stations)
    extremes = [v for v in valid if v[0] == s_min or v[0] == s_max]

    if not extremes:
        return None, None, "N/A"

    combos = {}
    for s, m, r in extremes:
        oc = r.get("Output_Case", r.get("Output Case", ""))
        st = r.get("Step_Type", r.get("Step Type", ""))
        key = f"{oc}|{st}"
        combos.setdefault(key, []).append((m, r))

    best_val = math.inf
    m1_final, m2_final = None, None
    best_key = None

    for key, items in combos.items():
        moments = [x[0] for x in items]
        if not moments:
            continue
        abs_moments = [abs(m) for m in moments]
        idx_min = abs_moments.index(min(abs_moments))
        idx_max = abs_moments.index(max(abs_moments))
        m1 = moments[idx_min]
        m2 = moments[idx_max]

        if abs(m2) > 1e-10:
            ratio = m1 / m2
            formula = min(34 - 12 * ratio, 40.0)
            if formula < best_val:
                best_val = formula
                m1_final, m2_final = m1, m2
                best_key = key

    if m1_final is None or m2_final is None:
        return None, None, "N/A"

    # Curvatura solo de la combinación crítica (como Diseño_Columnas)
    if best_key is not None:
        momentos_critico = [v[0] for v in combos[best_key]]
        has_pos = any(m > 0 for m in momentos_critico)
        has_neg = any(m < 0 for m in momentos_critico)
    else:
        momentos_critico = [v[1] for v in extremes]
        has_pos = any(m > 0 for m in momentos_critico)
        has_neg = any(m < 0 for m in momentos_critico)
    curvatura = "Doble" if has_pos and has_neg else "Simple"

    return m1_final, m2_final, curvatura


def _get_station_data(rows: list[dict]) -> tuple[Optional[dict], Optional[dict]]:
    """Obtiene datos de station inferior y superior."""
    valid = []
    for r in rows:
        try:
            s = float(r.get("Station", 0))
            valid.append((s, r))
        except (ValueError, TypeError):
            valid.append((0, r))

    if not valid:
        return None, None

    valid.sort(key=lambda x: x[0])
    r_inf = valid[0][1]
    r_sup = valid[-1][1]

    def extract(r):
        try:
            return {
                "pu": float(r.get("P", 0)),
                "m2": float(r.get("M2", 0)) if r.get("M2") is not None else None,
                "m3": float(r.get("M3", 0)) if r.get("M3") is not None else None,
            }
        except (ValueError, TypeError):
            return None

    return extract(r_inf), extract(r_sup)
