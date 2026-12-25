"""Irregular torsion: responsabilidad extraída del módulo irregularidades_verificacion."""

from __future__ import annotations


def verificar_torsional(delta_a: float, delta_b: float) -> dict:
    """
    Tabla 9 - Irregularidad torsional.
    delta_a, delta_b: desplazamientos relativos en extremos (incl. excentricidad accidental).
    """
    da, db = abs(float(delta_a)), abs(float(delta_b))
    delta_max = max(da, db)
    delta_prom = (da + db) / 2.0
    if delta_prom <= 0:
        return {"existe": False, "extrema": False, "delta_max": delta_max, "delta_prom": delta_prom, "ratio": None}
    ratio = delta_max / delta_prom
    extrema = ratio > 1.5
    existe = ratio > 1.3
    return {"existe": existe, "extrema": extrema, "delta_max": delta_max, "delta_prom": delta_prom, "ratio": round(ratio, 4)}


def verificar_torsional_todos(pares: list[tuple[float, float]]) -> list[dict]:
    """Verifica torsional por piso. pares: [(da,db), ...] desplazamientos relativos por piso."""
    return [{"piso": i + 1, **verificar_torsional(da, db)} for i, (da, db) in enumerate(pares)]


def calcular_relativos_desde_absolutos(
    abs_a: list[float],
    abs_b: list[float],
) -> list[tuple[float, float]]:
    """
    Calcula desplazamientos relativos (story drift) desde absolutos.
    abs_a, abs_b: desplazamientos absolutos en extremos por nivel (nivel 0 = base).
    Retorna [(da1,db1), (da2,db2), ...] donde da_i = abs_a[i] - abs_a[i-1].
    """
    pares = []
    u_a_ant, u_b_ant = 0.0, 0.0
    for i in range(len(abs_a)):
        da = abs_a[i] - u_a_ant
        db = abs_b[i] - u_b_ant
        pares.append((da, db))
        u_a_ant, u_b_ant = abs_a[i], abs_b[i]
    return pares
