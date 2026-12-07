"""Comandos y cálculos extraídos por responsabilidad; contratos públicos conservados."""

from __future__ import annotations
import math
from typing import Optional
from axis.interaction import InteractionSurface
from axis.columnas.extremos import _get_station_data


def compute_nominal_moments(
    esfuerzos_finales: list[dict],
    asignaciones: list[dict],
    diagramas_nominales: dict[str, list[dict]],
) -> list[dict]:
    """
    Calcula Mn2 y Mn3 para cada combinación usando diagramas nominales.

    Args:
        esfuerzos_finales: Esfuerzos amplificados
        asignaciones: Mapeo Unique_Name -> nombre diagrama nominal
        diagramas_nominales: {nombre_diagrama: [InteractionPoint dicts]}
    """
    asig_map = {
        str(a["Unique_Name"]).strip().upper(): str(a.get("Diagrama_Nominal", "")).strip() for a in asignaciones if a.get("Diagrama_Nominal")
    }

    results = []

    for un_norm, diagrama_nombre in asig_map.items():
        puntos = diagramas_nominales.get(diagrama_nombre)
        if not puntos:
            continue
        surface = InteractionSurface(puntos)

        elem_rows = [r for r in esfuerzos_finales if str(r.get("Unique_Name", "")).strip().upper() == un_norm]
        if not elem_rows:
            continue

        un_original = elem_rows[0].get("Unique_Name", un_norm)

        combos = {}
        for r in elem_rows:
            oc = r.get("Output_Case", r.get("Output Case", ""))
            st = r.get("Step_Type", r.get("Step Type", ""))
            key = f"{oc}|{st}"
            combos.setdefault(key, []).append(r)

        for combo_key, rows in combos.items():
            oc, st = combo_key.split("|", 1) if "|" in combo_key else (combo_key, "")
            inf, sup = _get_station_data(rows)
            if not inf or not sup:
                continue

            mn2_inf = _get_mn(surface, inf["pu"], inf.get("m2"), "m2")
            mn3_inf = _get_mn(surface, inf["pu"], inf.get("m3"), "m3")
            mn2_sup = _get_mn(surface, sup["pu"], sup.get("m2"), "m2")
            mn3_sup = _get_mn(surface, sup["pu"], sup.get("m3"), "m3")

            results.append(
                {
                    "Story": rows[0].get("Story", ""),
                    "Unique_Name": un_original,
                    "Load_Case": oc,
                    "Step_Type": st.strip(),
                    "Mn2_Inf": round(mn2_inf or 0.0, 4),
                    "Mn3_Inf": round(mn3_inf or 0.0, 4),
                    "Mn2_Sup": round(mn2_sup or 0.0, 4),
                    "Mn3_Sup": round(mn3_sup or 0.0, 4),
                }
            )

    return results


def _get_mn(surface: InteractionSurface, pu: float, m_val, axis: str) -> Optional[float]:
    if m_val is None or abs(float(m_val)) < 1e-6:
        return None
    m = float(m_val)
    if axis == "m2":
        angle = 90.0 if m >= 0 else 270.0
    else:
        angle = 0.0 if m >= 0 else 180.0
    try:
        mn = surface.get_moment_nominal(pu, angle)
        return abs(mn) if m >= 0 else -abs(mn)
    except Exception:
        return None
