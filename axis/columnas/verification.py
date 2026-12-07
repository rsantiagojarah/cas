"""Comandos y cálculos extraídos por responsabilidad; contratos públicos conservados."""

from __future__ import annotations
import math
from typing import Optional
from axis.interaction import InteractionSurface


def compute_pm_verification(
    esfuerzos_finales: list[dict],
    asignaciones: list[dict],
    diagramas_nominales: dict[str, list[dict]],
    diagramas_ultimos: dict[str, list[dict]],
) -> list[dict]:
    """Verificación P-M para todos los elementos con diagramas asignados."""
    asig_map = {}
    for a in asignaciones:
        un = str(a["Unique_Name"]).strip().upper()
        asig_map[un] = {
            "nominal": str(a.get("Diagrama_Nominal", "")).strip(),
            "ultimo": str(a.get("Diagrama_Ultimo", "")).strip(),
        }

    results = []

    for un_norm, diags in asig_map.items():
        nom_name = diags["nominal"]
        ult_name = diags["ultimo"] or nom_name
        pts_nom = diagramas_nominales.get(nom_name)
        pts_ult = diagramas_ultimos.get(ult_name)

        if not pts_ult:
            continue
        if not pts_nom:
            pts_nom = pts_ult

        surface_ult = InteractionSurface(pts_ult)

        elem_rows = [r for r in esfuerzos_finales if str(r.get("Unique_Name", "")).strip().upper() == un_norm]

        for row in elem_rows:
            try:
                story = str(row.get("Story", ""))
                oc = row.get("Output_Case", row.get("Output Case", "N/A"))
                pu = float(row.get("P", 0))
                m2 = float(row.get("M2", 0))
                m3_val = row.get("M3")
                m3 = float(m3_val) if m3_val is not None and str(m3_val).strip() else None

                is_biaxial = m3 is not None and abs(m3) > 1e-6

                if is_biaxial:
                    angle = math.degrees(math.atan2(m2, m3))
                    if angle < 0:
                        angle += 360.0
                    mu_equiv = math.sqrt(m2**2 + m3**2)
                else:
                    angle = 90.0 if m2 >= 0 else 270.0
                    mu_equiv = abs(m2)

                p_en_rango = surface_ult.pu_en_rango(pu)
                p_min, p_max = surface_ult.p_bounds()
                if p_en_rango:
                    cap = surface_ult.get_moment_nominal(pu, angle)
                else:
                    pu_ref = max(p_min, min(p_max, pu))
                    cap = surface_ult.get_moment_nominal(pu_ref, angle)
                ratio = surface_ult.demand_ratio(pu, m2, m3 if m3 is not None else 0.0)
                if not p_en_rango:
                    ratio = float("inf")

                results.append(
                    {
                        "Story": story,
                        "Unique_Name": row.get("Unique_Name", ""),
                        "Load_Case": str(oc),
                        "Pu": round(pu, 4),
                        "M2": round(m2, 4),
                        "M3": round(m3, 4) if m3 is not None else 0.0,
                        "Mu_Equiv": round(mu_equiv, 4),
                        "Cap_Ultima": round(cap, 4),
                        "Ratio": round(ratio, 4) if ratio != float("inf") else "inf",
                        "P_En_Rango": "Si" if p_en_rango else "No",
                        "Cumple": "Si" if p_en_rango and ratio <= 1.0 else "No",
                    }
                )
            except Exception:
                continue

    return results


def _ratio_float(val) -> float:
    if val in ("inf", "Inf", "INF"):
        return float("inf")
    try:
        return float(val)
    except (TypeError, ValueError):
        return 0.0


def compute_pm_summary(verificacion: list[dict]) -> list[dict]:
    """Resumen con el mayor ratio por Unique Name."""
    groups = {}
    for r in verificacion:
        key = (r["Story"], r["Unique_Name"])
        groups.setdefault(key, []).append(r)

    summary = []
    for (story, un), rows in groups.items():
        ratios = [_ratio_float(r.get("Ratio", 0)) for r in rows]
        max_ratio = max(ratios) if ratios else 0.0
        ratio_out = "inf" if max_ratio == float("inf") else round(max_ratio, 4)
        summary.append(
            {
                "Story": story,
                "Unique_Name": un,
                "Ratio_Max": ratio_out,
                "Cumple": "Si" if max_ratio <= 1.0 else "No",
            }
        )

    summary.sort(key=lambda x: -_ratio_float(x["Ratio_Max"]))
    return summary
