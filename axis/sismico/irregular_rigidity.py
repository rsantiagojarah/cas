"""Irregular rigidity: responsabilidad extraída del módulo irregularidades_verificacion."""

from __future__ import annotations


def verificar_piso_blando(
    k_i: float,
    k_sup: float,
    k_sup2: float | None = None,
    k_sup3: float | None = None,
) -> dict:
    """
    Tabla 8 - Irregularidad de rigidez (piso blando).
    k_i: rigidez lateral del piso en analisis.
    k_sup: rigidez del piso inmediato superior.
    k_sup2, k_sup3: opcionales para promedio de 3 pisos superiores.
    """
    ki = float(k_i)
    ksup = float(k_sup)
    if ksup <= 0:
        return {"existe": False, "ratio_sup": None, "ratio_prom3": None}
    ratio_sup = ki / ksup
    crit1 = ratio_sup < 0.70
    crit2 = False
    ratio_prom3 = None
    if k_sup2 is not None and k_sup3 is not None:
        prom = (ksup + float(k_sup2) + float(k_sup3)) / 3.0
        if prom > 0:
            ratio_prom3 = ki / prom
            crit2 = ratio_prom3 < 0.80
    existe = crit1 or crit2
    return {"existe": existe, "ratio_sup": round(ratio_sup, 4), "ratio_prom3": round(ratio_prom3, 4) if ratio_prom3 is not None else None}


def verificar_piso_blando_todos(rigideces: list[float]) -> list[dict]:
    """
    Verifica piso blando para todos los entrepisos.
    rigideces: [k1, k2, ..., kn] de abajo hacia arriba (k1=base, kn=azotea).
    Retorna lista de dict por cada entrepiso (azotea no se verifica).
    """
    ks = [float(k) for k in rigideces]
    if len(ks) < 2:
        return []
    resultados: list[dict] = []
    for i in range(len(ks) - 1):
        k_sup2 = ks[i + 2] if i + 2 < len(ks) else None
        k_sup3 = ks[i + 3] if i + 3 < len(ks) else None
        r = verificar_piso_blando(ks[i], ks[i + 1], k_sup2, k_sup3)
        resultados.append({"piso": i + 1, "k_i": ks[i], "k_sup": ks[i + 1], **r})
    return resultados


def verificar_extrema_rigidez(
    k_i: float,
    k_sup: float,
    k_sup2: float | None = None,
    k_sup3: float | None = None,
) -> dict:
    """Tabla 8 - Irregularidad extrema de rigidez."""
    ki = float(k_i)
    ksup = float(k_sup)
    if ksup <= 0:
        return {"existe": False, "ratio_sup": None, "ratio_prom3": None}
    ratio_sup = ki / ksup
    crit1 = ratio_sup < 0.60
    crit2 = False
    ratio_prom3 = None
    if k_sup2 is not None and k_sup3 is not None:
        prom = (ksup + float(k_sup2) + float(k_sup3)) / 3.0
        if prom > 0:
            ratio_prom3 = ki / prom
            crit2 = ratio_prom3 < 0.70
    existe = crit1 or crit2
    return {"existe": existe, "ratio_sup": round(ratio_sup, 4), "ratio_prom3": round(ratio_prom3, 4) if ratio_prom3 is not None else None}


def verificar_extrema_rigidez_todos(rigideces: list[float]) -> list[dict]:
    """Verifica irregularidad extrema de rigidez para todos los entrepisos."""
    ks = [float(k) for k in rigideces]
    if len(ks) < 2:
        return []
    resultados: list[dict] = []
    for i in range(len(ks) - 1):
        k_sup2 = ks[i + 2] if i + 2 < len(ks) else None
        k_sup3 = ks[i + 3] if i + 3 < len(ks) else None
        r = verificar_extrema_rigidez(ks[i], ks[i + 1], k_sup2, k_sup3)
        resultados.append({"piso": i + 1, "k_i": ks[i], "k_sup": ks[i + 1], **r})
    return resultados


def verificar_rigidez_unificado(rigideces: list[float]) -> list[dict]:
    """
    Verificacion unificada: piso blando y extrema rigidez en un solo calculo.
    Retorna por piso: clasificacion (Regular|Piso blando|Extrema), Ia.
    """
    ks = [float(k) for k in rigideces]
    if len(ks) < 2:
        return []
    resultados: list[dict] = []
    for i in range(len(ks) - 1):
        ki, ksup = ks[i], ks[i + 1]
        k_sup2 = ks[i + 2] if i + 2 < len(ks) else None
        k_sup3 = ks[i + 3] if i + 3 < len(ks) else None
        ratio_sup = ki / ksup if ksup > 0 else None
        ratio_prom3 = None
        if k_sup2 is not None and k_sup3 is not None:
            prom = (ksup + k_sup2 + k_sup3) / 3.0
            ratio_prom3 = ki / prom if prom > 0 else None
        extrema = (ratio_sup is not None and ratio_sup < 0.60) or (ratio_prom3 is not None and ratio_prom3 < 0.70)
        piso_blando = (ratio_sup is not None and ratio_sup < 0.70) or (ratio_prom3 is not None and ratio_prom3 < 0.80)
        if extrema:
            clasif, ia = "Extrema", 0.50
        elif piso_blando:
            clasif, ia = "Piso blando", 0.75
        else:
            clasif, ia = "Regular", 1.0
        resultados.append(
            {
                "piso": i + 1,
                "k_i": ki,
                "k_sup": ksup,
                "ratio_sup": round(ratio_sup, 4) if ratio_sup is not None else None,
                "ratio_prom3": round(ratio_prom3, 4) if ratio_prom3 is not None else None,
                "clasificacion": clasif,
                "Ia": ia,
            }
        )
    # Azotea: no tiene piso superior, no se verifica. Se agrega fila con k_sup=0 para mostrar 8 pisos.
    resultados.append(
        {
            "piso": len(ks),
            "k_i": ks[-1],
            "k_sup": 0,
            "ratio_sup": None,
            "ratio_prom3": None,
            "clasificacion": "N/A",
            "Ia": 1.0,
        }
    )
    return resultados
