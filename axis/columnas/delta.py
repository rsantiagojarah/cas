"""Comandos y cálculos extraídos por responsabilidad; contratos públicos conservados."""

from __future__ import annotations
import math
from typing import Optional
from axis.interaction import InteractionSurface


def compute_delta(
    props: list[dict],
    cm_results: list[dict],
    esfuerzos: list[dict],
    segundo_orden: list[dict],
) -> list[dict]:
    """
    Calcula EI, Pc y delta por columna y dirección.
    EI = (0.4*Ec*I)/(1+Bd). Análisis en X usa Iy; análisis en Y usa Ix.
    Pc = pi²*EI/(k*lu)²
    delta = Cm/(1-0.75*Pu/Pc) >= 1.0
    """
    cm_map = {r["Unique_Name"]: r for r in cm_results}
    pu_map = _calc_pu_max(esfuerzos)

    ignorar_map = {}
    for r in segundo_orden:
        key = (r["Story"], r["Unique_Name"], r["Direction"])
        ignorar_map[key] = r.get("Ignorar_2do_Orden", "No") == "Si"

    results = []
    for prop in props:
        un = prop["Unique_Name"]
        story = prop.get("Story", "")
        ec = float(prop.get("Ec", 0))
        bd = float(prop.get("Bd", 0.5))
        k = float(prop.get("k", 1.0))
        lu = float(prop.get("lu", 0))

        I_fallback = float(prop.get("I", 0))
        Ix = float(prop.get("Ix", I_fallback))
        Iy = float(prop.get("Iy", I_fallback))

        pu = pu_map.get(un, 0.0)
        cm_row = cm_map.get(un, {})
        cm_x = float(cm_row.get("Cm_X", 1.0))
        cm_y = float(cm_row.get("Cm_Y", 1.0))

        # Dirección X → Iy; dirección Y → Ix (misma convención que paso 3)
        ei_x = _calc_ei(ec, Iy, bd)
        ei_y = _calc_ei(ec, Ix, bd)
        pc_x = _calc_pc(ei_x, k, lu)
        pc_y = _calc_pc(ei_y, k, lu)
        delta_x = _calc_delta(cm_x, pu, pc_x)
        delta_y = _calc_delta(cm_y, pu, pc_y)

        if ignorar_map.get((story, un, "X"), False):
            delta_x = 1.0
        if ignorar_map.get((story, un, "Y"), False):
            delta_y = 1.0

        results.append(
            {
                "Story": story,
                "Unique_Name": un,
                "Pu": round(pu, 2),
                "EI_X": round(ei_x, 2),
                "Pc_X": round(pc_x, 2),
                "Cm_X": round(cm_x, 4),
                "Delta_X": round(delta_x, 4),
                "EI_Y": round(ei_y, 2),
                "Pc_Y": round(pc_y, 2),
                "Cm_Y": round(cm_y, 4),
                "Delta_Y": round(delta_y, 4),
            }
        )

    return results


def _calc_pu_max(esfuerzos: list[dict]) -> dict[str, float]:
    """Pu máximo (absoluto) por unique_name, convertido a kg."""
    result = {}
    for r in esfuerzos:
        un = r.get("Unique_Name", "")
        try:
            p = abs(float(r.get("P", 0))) * 1000.0
        except (ValueError, TypeError):
            continue
        result[un] = max(result.get(un, 0.0), p)
    return result


def _calc_ei(ec: float, ig: float, bd: float) -> float:
    if bd < 0:
        bd = 0.5
    denom = 1.0 + bd
    if denom == 0:
        return 0.0
    return (0.4 * ec * ig) / denom


def _calc_pc(ei: float, k: float, lu: float) -> float:
    if ei <= 0 or k <= 0 or lu <= 0:
        return 0.0
    denom = (k * lu) ** 2
    if denom == 0:
        return 0.0
    return (math.pi**2 * ei) / denom


def _calc_delta(cm: float, pu: float, pc: float) -> float:
    if pu <= 0 or pc <= 0:
        return max(1.0, cm)
    denom = 1.0 - 0.75 * (pu / pc)
    if denom <= 0.001:
        return 1.0
    return max(1.0, cm / denom)
