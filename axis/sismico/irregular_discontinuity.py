"""Irregular discontinuity: responsabilidad extraída del módulo irregularidades_verificacion."""

from __future__ import annotations


def verificar_discontinuidad_sistemas(
    pct_cortante_discontinuos: float,
) -> dict:
    """
    Tabla 8 - Discontinuidad en sistemas resistentes.
    pct_cortante_discontinuos: % del cortante de piso en elementos con desalineamiento.
    """
    pct = float(pct_cortante_discontinuos)
    existe = pct > 10
    return {"existe": existe, "pct": round(pct, 2)}


def verificar_discontinuidad_sistemas_todos(pct_por_piso: list[float]) -> list[dict]:
    """Verifica discontinuidad por piso. pct_por_piso: [pct1, pct2, ...]."""
    return [{"piso": i + 1, **verificar_discontinuidad_sistemas(p)} for i, p in enumerate(pct_por_piso)]


def verificar_discontinuidad_extrema(
    pct_cortante_discontinuos: float,
) -> dict:
    """Tabla 8 - Discontinuidad extrema en sistemas resistentes."""
    pct = float(pct_cortante_discontinuos)
    existe = pct > 25
    return {"existe": existe, "pct": round(pct, 2)}


def verificar_discontinuidad_extrema_todos(pct_por_piso: list[float]) -> list[dict]:
    """Verifica discontinuidad extrema por piso."""
    return [{"piso": i + 1, **verificar_discontinuidad_extrema(p)} for i, p in enumerate(pct_por_piso)]


def verificar_discontinuidad_por_desalineamiento(
    desalineamiento_por_piso: list[float],
) -> list[dict]:
    """
    Verificacion por desalineamiento vertical (E.030 Tabla 8).
    desalineamiento_por_piso: [d1, d2, ...] = desalineamiento vertical (% de la
    dimension del elemento) en cada piso. Existe cuando desplazamiento del eje
    > 25% de la dimension. d>25% -> Discontinuidad (Ia=0.80); else Regular (Ia=1.0).
    Para extrema se requiere ademas el % de cortante en elementos discontinuos.
    """
    resultados: list[dict] = []
    for i, d in enumerate(desalineamiento_por_piso):
        val = float(d)
        if val > 25:
            clasif, ia = "Discontinuidad", 0.80
        else:
            clasif, ia = "Regular", 1.0
        resultados.append(
            {
                "piso": i + 1,
                "Desalineamiento": round(val, 2),
                "clasificacion": clasif,
                "Ia": ia,
            }
        )
    return resultados


def verificar_discontinuidad_por_longitud_desplazamiento(
    pares_longitud_desplazamiento: list[tuple[float, float]],
) -> list[dict]:
    """
    Verificacion por desalineamiento vertical (E.030 Tabla 8).
    Input: [(L1,d1), (L2,d2), ...] = (longitud del elemento, distancia de desalineamiento)
    por piso. Si no hay desalineamiento, d=0.
    Calcula pct = (d/L)*100. Si pct>25% -> Discontinuidad (Ia=0.80); else Regular (Ia=1.0).
    """
    resultados: list[dict] = []
    for i, (L, d) in enumerate(pares_longitud_desplazamiento):
        longitud = float(L)
        desplazamiento = float(d)
        if longitud <= 0:
            pct = 0.0
        else:
            pct = (desplazamiento / longitud) * 100.0
        if pct > 25:
            clasif, ia = "Discontinuidad", 0.80
        else:
            clasif, ia = "Regular", 1.0
        resultados.append(
            {
                "piso": i + 1,
                "L": round(longitud, 2),
                "d": round(desplazamiento, 2),
                "d/L%": round(pct, 2),
                "clasificacion": clasif,
                "Ia": ia,
            }
        )
    return resultados


def verificar_discontinuidad_unificado(pct_por_piso: list[float]) -> list[dict]:
    """
    Verificacion unificada (legacy): pct cortante en elementos discontinuos.
    pct>25% -> Extrema (Ia=0.60); pct>10% -> Discontinuidad (Ia=0.80); else Regular (Ia=1.0).
    """
    resultados: list[dict] = []
    for i, pct in enumerate(pct_por_piso):
        p = float(pct)
        if p > 25:
            clasif, ia = "Extrema", 0.60
        elif p > 10:
            clasif, ia = "Discontinuidad", 0.80
        else:
            clasif, ia = "Regular", 1.0
        resultados.append({"piso": i + 1, "pct": round(p, 2), "clasificacion": clasif, "Ia": ia})
    return resultados


def verificar_discontinuidad_unificado_desalineamiento(
    pares_longitud_desplazamiento: list[tuple[float, float]],
) -> list[dict]:
    """
    Verificacion por desalineamiento vertical (E.030 Tabla 8).
    Input: [(L1,d1), (L2,d2), ...] = (longitud elemento, distancia desalineamiento) por piso.
    Calcula pct=(d/L)*100. pct>25% -> Discontinuidad (Ia=0.80); else Regular (Ia=1.0).
    """
    return verificar_discontinuidad_por_longitud_desplazamiento(pares_longitud_desplazamiento)
