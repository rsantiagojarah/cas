"""Irregular strength: responsabilidad extraída del módulo irregularidades_verificacion."""

from __future__ import annotations


def verificar_piso_debil(v_res_i: float, v_res_sup: float) -> dict:
    """Tabla 8 - Irregularidad de resistencia (piso debil)."""
    vi, vsup = float(v_res_i), float(v_res_sup)
    if vsup <= 0:
        return {"existe": False, "ratio": None}
    ratio = vi / vsup
    return {"existe": ratio < 0.80, "ratio": round(ratio, 4)}


def verificar_piso_debil_todos(resistencias: list[float]) -> list[dict]:
    """Verifica piso debil para todos los entrepisos. resistencias: [V1 V2 ... Vn]."""
    vs = [float(v) for v in resistencias]
    if len(vs) < 2:
        return []
    return [{"piso": i + 1, "V_res_i": vs[i], "V_res_sup": vs[i + 1], **verificar_piso_debil(vs[i], vs[i + 1])} for i in range(len(vs) - 1)]


def verificar_extrema_resistencia(v_res_i: float, v_res_sup: float) -> dict:
    """Tabla 8 - Irregularidad extrema de resistencia."""
    vi, vsup = float(v_res_i), float(v_res_sup)
    if vsup <= 0:
        return {"existe": False, "ratio": None}
    ratio = vi / vsup
    return {"existe": ratio < 0.65, "ratio": round(ratio, 4)}


def verificar_extrema_resistencia_todos(resistencias: list[float]) -> list[dict]:
    """Verifica irregularidad extrema de resistencia para todos los entrepisos."""
    vs = [float(v) for v in resistencias]
    if len(vs) < 2:
        return []
    return [
        {"piso": i + 1, "V_res_i": vs[i], "V_res_sup": vs[i + 1], **verificar_extrema_resistencia(vs[i], vs[i + 1])}
        for i in range(len(vs) - 1)
    ]


def verificar_resistencia_unificado(resistencias: list[float]) -> list[dict]:
    """
    Verificacion unificada: piso debil y extrema resistencia en un solo calculo.
    Retorna por piso: clasificacion (Regular|Piso debil|Extrema), Ia.
    """
    vs = [float(v) for v in resistencias]
    if len(vs) < 2:
        return []
    resultados: list[dict] = []
    for i in range(len(vs) - 1):
        vi, vsup = vs[i], vs[i + 1]
        ratio = vi / vsup if vsup > 0 else None
        if ratio is None:
            clasif, ia = "Regular", 1.0
        elif ratio < 0.65:
            clasif, ia = "Extrema", 0.50
        elif ratio < 0.80:
            clasif, ia = "Piso debil", 0.75
        else:
            clasif, ia = "Regular", 1.0
        resultados.append(
            {
                "piso": i + 1,
                "V_res_i": vi,
                "V_res_sup": vsup,
                "ratio": round(ratio, 4) if ratio is not None else None,
                "clasificacion": clasif,
                "Ia": ia,
            }
        )
    # Azotea: no tiene piso superior, no se verifica. Se agrega fila para mostrar todos los pisos.
    resultados.append(
        {
            "piso": len(vs),
            "V_res_i": vs[-1],
            "V_res_sup": 0,
            "ratio": None,
            "clasificacion": "N/A",
            "Ia": 1.0,
        }
    )
    return resultados
