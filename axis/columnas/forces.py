"""Comandos y cálculos extraídos por responsabilidad; contratos públicos conservados."""

from __future__ import annotations
import math
from typing import Optional
from axis.interaction import InteractionSurface


def compute_final_forces(
    esfuerzos: list[dict],
    delta_results: list[dict],
) -> list[dict]:
    """
    Amplifica momentos: M2_final = M2 * Delta_Y, M3_final = M3 * Delta_X.
    """
    delta_map = {}
    for r in delta_results:
        delta_map[r["Unique_Name"]] = {
            "Delta_X": float(r.get("Delta_X", 1.0)),
            "Delta_Y": float(r.get("Delta_Y", 1.0)),
        }

    results = []
    for row in esfuerzos:
        new_row = dict(row)
        un = row.get("Unique_Name", "")
        deltas = delta_map.get(un, {"Delta_X": 1.0, "Delta_Y": 1.0})

        try:
            m2 = float(row.get("M2", 0))
            new_row["M2"] = round(m2 * deltas["Delta_Y"], 6)
        except (ValueError, TypeError):
            pass

        try:
            m3 = float(row.get("M3", 0))
            new_row["M3"] = round(m3 * deltas["Delta_X"], 6)
        except (ValueError, TypeError):
            pass

        results.append(new_row)

    return results
