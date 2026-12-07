"""Irregular plan: responsabilidad extraída del módulo irregularidades_verificacion."""

from __future__ import annotations


def verificar_esquinas_entrantes(
    dim_entrante_a: float,
    dim_entrante_b: float,
    dim_total_a: float,
    dim_total_b: float,
) -> dict:
    """
    Tabla 9 - Esquinas entrantes.
    dim_entrante_a/b: dimension del entrante en cada direccion.
    dim_total_a/b: dimension total en planta en cada direccion.
    """
    ea, eb = float(dim_entrante_a), float(dim_entrante_b)
    ta, tb = float(dim_total_a), float(dim_total_b)
    if ta <= 0 or tb <= 0:
        return {"existe": False, "pct_a": None, "pct_b": None}
    pct_a = (ea / ta) * 100
    pct_b = (eb / tb) * 100
    existe = pct_a > 20 and pct_b > 20
    return {"existe": existe, "pct_a": round(pct_a, 2), "pct_b": round(pct_b, 2)}


def verificar_esquinas_entrantes_todos(datos: list[tuple[float, float, float, float]]) -> list[dict]:
    """Verifica esquinas entrantes por piso. datos: [(ea,eb,ta,tb), ...] por piso."""
    resultados: list[dict] = []
    for i, (ea, eb, ta, tb) in enumerate(datos):
        r = verificar_esquinas_entrantes(ea, eb, ta, tb)
        resultados.append({"piso": i + 1, "pct_a": r["pct_a"], "pct_b": r["pct_b"], **r})
    return resultados


def verificar_diafragma(
    area_abertura: float,
    area_bruta: float,
    seccion_neta: float | None = None,
    seccion_total: float | None = None,
) -> dict:
    """
    Tabla 9 - Discontinuidad del diafragma.
    Criterio 1: area_abertura > 50% area_bruta.
    Criterio 2 (opcional): seccion_neta < 25% seccion_total.
    """
    ab, br = float(area_abertura), float(area_bruta)
    if br <= 0:
        return {"existe": False, "pct_abertura": None, "pct_seccion": None}
    pct_abertura = (ab / br) * 100
    crit1 = pct_abertura > 50
    crit2 = False
    pct_seccion = None
    if seccion_neta is not None and seccion_total is not None:
        sn, st = float(seccion_neta), float(seccion_total)
        if st > 0:
            pct_seccion = (sn / st) * 100
            crit2 = pct_seccion < 25
    existe = crit1 or crit2
    return {
        "existe": existe,
        "pct_abertura": round(pct_abertura, 2),
        "pct_seccion": round(pct_seccion, 2) if pct_seccion is not None else None,
    }


def verificar_diafragma_todos(datos: list[tuple[float, float, float | None, float | None]]) -> list[dict]:
    """Verifica diafragma por piso. datos: [(ab,br,sn?,st?), ...]."""
    resultados: list[dict] = []
    for i, row in enumerate(datos):
        ab, br = row[0], row[1]
        sn = row[2] if len(row) > 2 else None
        st = row[3] if len(row) > 3 else None
        r = verificar_diafragma(ab, br, sn, st)
        resultados.append({"piso": i + 1, "pct_abertura": r["pct_abertura"], **r})
    return resultados


def verificar_sistemas_no_paralelos(
    angulo_grados: float,
    pct_cortante_no_paralelos: float,
) -> dict:
    """
    Tabla 9 - Sistemas no paralelos.
    angulo_grados: angulo entre ejes de marcos/muros.
    pct_cortante_no_paralelos: % del cortante de piso en elementos no paralelos.
    """
    ang = float(angulo_grados)
    pct = float(pct_cortante_no_paralelos)
    existe = ang > 30 and pct > 10
    return {"existe": existe, "angulo": ang, "pct_cortante": pct}


def verificar_sistemas_no_paralelos_todos(datos: list[tuple[float, float]]) -> list[dict]:
    """Verifica sistemas no paralelos por piso. datos: [(angulo,pct), ...]."""
    resultados: list[dict] = []
    for i, (ang, pct) in enumerate(datos):
        r = verificar_sistemas_no_paralelos(ang, pct)
        resultados.append({"piso": i + 1, **r})
    return resultados
