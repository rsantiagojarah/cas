"""Compresión permanente de contacto: criterio conservador del flujo original."""

import math


def contact_normal(records, pier, story, cases, factor=0.9):
    if not math.isfinite(factor) or not 0 <= factor <= 1:
        raise ValueError("El factor de contacto debe estar entre cero y uno.")
    rows = [row for row in records if str(row.get("Pier", "")).strip() == pier
            and str(row.get("Story", "")).strip() == story and str(row.get("Location", "")).lower() == "bottom"
            and row.get("Output Case") in cases]
    if not cases or {row["Output Case"] for row in rows} != set(cases):
        return dict(known=False, normal_kg=0, source="Casos permanentes incompletos; se dimensiona conservadoramente sin contacto.")
    compression_tf = max(0, -max(float(row["P"]) for row in rows))
    return dict(known=True, normal_kg=factor * compression_tf * 1000, compression_tf=compression_tf, factor=factor,
                source="Mínima compresión disponible entre casos permanentes Bottom, sin sumar sus máximos.", source_rows=rows)
