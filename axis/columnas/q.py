"""Comandos y cálculos extraídos por responsabilidad; contratos públicos conservados."""

from __future__ import annotations
import math
from typing import Optional
from axis.interaction import InteractionSurface


def compute_q_table(
    forces: list[dict],
    drifts: list[dict],
    heights: list[dict],
    r_x: float = 8.0,
    r_y: float = 8.0,
) -> list[dict]:
    """
    Calcula el índice Q por piso y dirección.
    Drift_R = Drift * 0.75 * R.
    """
    stories_forces = {r["Story"] for r in forces if "Story" in r}
    story_col = "Story" if any("Story" in h for h in heights) else "Name"
    stories_heights = {h[story_col] for h in heights if story_col in h}
    common = sorted(stories_forces & stories_heights)

    height_map = {}
    for h in heights:
        s = h.get(story_col, h.get("Story", ""))
        try:
            height_map[s] = float(h.get("Height", 0))
        except (ValueError, TypeError):
            pass

    drift_map = {}
    for d in drifts:
        key = (d.get("Story", ""), d.get("Output_Case", d.get("Output Case", "")))
        try:
            val = float(d.get("Drift", 0))
            if key not in drift_map or val > drift_map[key]:
                drift_map[key] = val
        except (ValueError, TypeError):
            pass

    results = []
    for story in common:
        he = height_map.get(story)
        if not he or he <= 0:
            continue

        drift_x_key = next(
            ((s, c) for (s, c) in drift_map if s == story and "SPX" in c.upper()),
            None,
        )
        drift_y_key = next(
            ((s, c) for (s, c) in drift_map if s == story and "SPY" in c.upper()),
            None,
        )

        drift_x_raw = drift_map.get(drift_x_key) if drift_x_key else None
        drift_y_raw = drift_map.get(drift_y_key) if drift_y_key else None

        drift_r_x = drift_x_raw * 0.75 * r_x if drift_x_raw is not None else None
        drift_r_y = drift_y_raw * 0.75 * r_y if drift_y_raw is not None else None

        for direction, drift_r, col_v in [("X", drift_r_x, "VX"), ("Y", drift_r_y, "VY")]:
            if drift_r is None:
                continue
            q_res = _calc_q_direction(forces, story, direction, drift_r, he, col_v)
            if q_res:
                results.append(q_res)

    return results


def _calc_q_direction(
    forces: list[dict],
    story: str,
    direction: str,
    drift_r: float,
    he: float,
    col_v: str,
) -> Optional[dict]:
    sx_filter = "SX" if direction == "X" else "SY"
    candidates = [r for r in forces if r.get("Story") == story and sx_filter in str(r.get("Output_Case", r.get("Output Case", ""))).upper()]
    if not candidates:
        return None

    q_max = -math.inf
    best = None
    for row in candidates:
        try:
            pu = float(row["P"])
            vus = abs(float(row[col_v]))
        except (KeyError, ValueError, TypeError):
            continue
        if vus == 0:
            continue
        q = (pu * drift_r) / vus
        if q > q_max:
            q_max = q
            best = row

    if best is None:
        return None

    oc = str(best.get("Output_Case", best.get("Output Case", "")))
    st = best.get("Step_Type", best.get("Step Type", ""))
    label = f"{oc} ({st})" if st else oc

    return {
        "Story": story,
        "Direction": direction,
        "Selected_Case": label,
        "Pu": float(best["P"]),
        "Vus": abs(float(best[col_v])),
        "Drift_R": drift_r,
        "he": he,
        "Delta_o": drift_r * he,
        "Q": q_max,
        "Classification": "Arriostrado" if q_max <= 0.06 else "No arriostrado",
    }
