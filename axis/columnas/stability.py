"""Comandos y cálculos extraídos por responsabilidad; contratos públicos conservados."""

from __future__ import annotations
import math
from typing import Optional
from axis.interaction import InteractionSurface


def compute_second_order(
    esbeltez: list[dict],
    props: list[dict],
    q_results: list[dict],
) -> list[dict]:
    """
    Evalúa si se pueden ignorar efectos de segundo orden.
    Arriostrado: (k*lu)/r <= 34-12*(M1/M2) <= 40
    No arriostrado: (k*lu)/r < 22
    Análisis en dirección X usa inercia Iy; análisis en dirección Y usa inercia Ix.
    """
    props_map = {p["Unique_Name"]: p for p in props}
    q_map = {(r["Story"], r["Direction"]): r["Classification"] for r in q_results}

    results = []
    for row in esbeltez:
        un = row["Unique_Name"]
        story = row["Story"]
        prop = props_map.get(un)
        if not prop:
            continue

        k = float(prop.get("k", 1.0))
        lu = float(prop.get("lu", 0.0))
        Ag = float(prop.get("Ag", 0.0))

        I_fallback = float(prop.get("I", 0.0))
        Ix = float(prop.get("Ix", I_fallback))
        Iy = float(prop.get("Iy", I_fallback))
        # Dirección X → Iy; dirección Y → Ix (inercia que resiste la flexión en esa dirección)
        I_map = {"X": Iy, "Y": Ix}

        for direction in ["X", "Y"]:
            I_dir = I_map[direction]
            r_dir = math.sqrt(I_dir / Ag) if Ag > 0 and I_dir >= 0 else 0.0
            klu_r = (k * lu) / r_dir if r_dir > 1e-10 else 0.0

            m1 = float(row.get(f"M1_{direction}", 0))
            m2 = float(row.get(f"M2_{direction}", 0))
            ratio = m1 / m2 if abs(m2) > 1e-10 else 0.0
            formula = min(34 - 12 * ratio, 40.0)

            clasif = q_map.get((story, direction), "No arriostrado")
            es_arriostrado = clasif == "Arriostrado"

            if es_arriostrado:
                ignorar = klu_r <= formula
            else:
                ignorar = klu_r < 22

            results.append(
                {
                    "Story": story,
                    "Unique_Name": un,
                    "Direction": direction,
                    "Arriostrado": "Si" if es_arriostrado else "No",
                    "k": k,
                    "I": round(I_dir, 4),
                    "r": round(r_dir, 4),
                    "lu": lu,
                    "M1/M2": round(ratio, 4),
                    "34-12(M1/M2)": round(formula, 2),
                    "(k*lu)/r": round(klu_r, 2),
                    "Ignorar_2do_Orden": "Si" if ignorar else "No",
                }
            )

    return results
