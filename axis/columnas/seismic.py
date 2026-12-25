"""Comandos y cálculos extraídos por responsabilidad; contratos públicos conservados."""

from __future__ import annotations
import math
from typing import Optional
from axis.interaction import InteractionSurface


def compute_seismic_states(mn_results: list[dict]) -> list[dict]:
    """
    Sísmicos: Estado 1 (Mn Inf Max + Mn Sup Min), Estado 2 (Mn Inf Min + Mn Sup Max).
    No sísmicos: mantiene momentos en valor absoluto.
    """
    groups = {}
    for r in mn_results:
        key = (r["Story"], r["Unique_Name"], r["Load_Case"])
        groups.setdefault(key, []).append(r)

    results = []
    for (story, un, lc), group in groups.items():
        failed = next((r for r in group if r.get("Estado") == "NO CUMPLE"), None)
        if failed is not None:
            results.append({"Story": story, "Unique_Name": un, "Load_Case": lc,
                            "Mn2_Inf": None, "Mn2_Sup": None, "Mn3_Inf": None, "Mn3_Sup": None,
                            "Estado": "NO CUMPLE", "Motivo": failed["Motivo"]})
            continue
        if any(r.get("Estado") == "SIN VERIFICAR" for r in group):
            results.append({"Story": story, "Unique_Name": un, "Load_Case": lc,
                            "Mn2_Inf": None, "Mn2_Sup": None, "Mn3_Inf": None, "Mn3_Sup": None,
                            "Estado": "SIN VERIFICAR", "Motivo": "Capacidades nominales pendientes."})
            continue
        is_seismic = "SX" in lc.upper() or "SY" in lc.upper()

        if is_seismic:
            max_rows = [r for r in group if r.get("Step_Type", "").strip().upper() == "MAX"]
            min_rows = [r for r in group if r.get("Step_Type", "").strip().upper() == "MIN"]

            if max_rows and min_rows:
                mx = max_rows[0]
                mn = min_rows[0]
                results.append(
                    {
                        "Story": story,
                        "Unique_Name": un,
                        "Load_Case": lc,
                        "Mn2_Inf": abs(float(mx.get("Mn2_Inf", 0))),
                        "Mn2_Sup": abs(float(mn.get("Mn2_Sup", 0))),
                        "Mn3_Inf": abs(float(mx.get("Mn3_Inf", 0))),
                        "Mn3_Sup": abs(float(mn.get("Mn3_Sup", 0))),
                    }
                )
                results.append(
                    {
                        "Story": story,
                        "Unique_Name": un,
                        "Load_Case": lc,
                        "Mn2_Inf": abs(float(mn.get("Mn2_Inf", 0))),
                        "Mn2_Sup": abs(float(mx.get("Mn2_Sup", 0))),
                        "Mn3_Inf": abs(float(mn.get("Mn3_Inf", 0))),
                        "Mn3_Sup": abs(float(mx.get("Mn3_Sup", 0))),
                    }
                )
            else:
                r0 = group[0]
                results.append(
                    {
                        "Story": story,
                        "Unique_Name": un,
                        "Load_Case": lc,
                        "Mn2_Inf": abs(float(r0.get("Mn2_Inf", 0))),
                        "Mn2_Sup": abs(float(r0.get("Mn2_Sup", 0))),
                        "Mn3_Inf": abs(float(r0.get("Mn3_Inf", 0))),
                        "Mn3_Sup": abs(float(r0.get("Mn3_Sup", 0))),
                    }
                )
        else:
            r0 = group[0]
            results.append(
                {
                    "Story": story,
                    "Unique_Name": un,
                    "Load_Case": lc,
                    "Mn2_Inf": abs(float(r0.get("Mn2_Inf", 0))),
                    "Mn2_Sup": abs(float(r0.get("Mn2_Sup", 0))),
                    "Mn3_Inf": abs(float(r0.get("Mn3_Inf", 0))),
                    "Mn3_Sup": abs(float(r0.get("Mn3_Sup", 0))),
                }
            )

    for row in results:
        row.setdefault("Estado", "VERIFICADO")
        row.setdefault("Motivo", "")
    return results
