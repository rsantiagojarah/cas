"""Irregular mass: responsabilidad extraída del módulo irregularidades_verificacion."""

from __future__ import annotations


def verificar_masa(peso_i: float, peso_adyacente: float) -> dict:
    """Tabla 8 - Irregularidad de masa o peso."""
    pi, pa = float(peso_i), float(peso_adyacente)
    if pa <= 0:
        return {"existe": False, "ratio": None}
    ratio = pi / pa
    return {"existe": ratio > 1.5, "ratio": round(ratio, 4)}


def verificar_masa_todos(pesos: list[float], hay_sotano: bool = False) -> list[dict]:
    """
    Verifica irregularidad de masa para todos los pisos. pesos: [P1 P2 ... Pn].
    Si hay_sotano=True, el primer piso (sótano) no aplica criterio (Tabla 8)
    y no se usa como adyacente para el piso superior.
    """
    ps = [float(p) for p in pesos]
    if len(ps) < 2:
        return []
    resultados: list[dict] = []
    for i in range(len(ps)):
        # Sótano (primer piso): no aplica criterio (Tabla 8).
        if hay_sotano and i == 0:
            resultados.append(
                {
                    "piso": i + 1,
                    "peso": ps[i],
                    "existe": False,
                    "ratio": None,
                    "aplica": False,
                }
            )
            continue
        # Azotea: no aplica criterio de irregularidad de masa (Tabla 8).
        if i == len(ps) - 1:
            resultados.append(
                {
                    "piso": i + 1,
                    "peso": ps[i],
                    "existe": False,
                    "ratio": None,
                    "aplica": False,
                }
            )
            continue
        existe = False
        ratio = None
        # Comparar con piso inferior (no usar sótano como adyacente).
        if i > 0 and ps[i - 1] > 0 and not (hay_sotano and i == 1):
            r = ps[i] / ps[i - 1]
            if r > 1.5:
                existe = True
            ratio = round(r, 4)
        # No comparar con azotea (ultimo piso).
        if i < len(ps) - 2 and ps[i + 1] > 0:
            r = ps[i] / ps[i + 1]
            if r > 1.5:
                existe = True
            ratio = round(r if ratio is None else max(ratio, r), 4)
        resultados.append(
            {
                "piso": i + 1,
                "peso": ps[i],
                "existe": existe,
                "ratio": ratio,
                "aplica": True,
            }
        )
    return resultados


def verificar_geometrica_vertical(dim_i: float, dim_adyacente: float) -> dict:
    """Tabla 8 - Irregularidad geometrica vertical."""
    di, da = float(dim_i), float(dim_adyacente)
    if da <= 0:
        return {"existe": False, "ratio": None}
    ratio = di / da
    return {"existe": ratio > 1.3, "ratio": round(ratio, 4)}


def verificar_geometrica_vertical_todos(dimensiones: list[float]) -> list[dict]:
    """Verifica irregularidad geometrica vertical. dimensiones: [D1 D2 ... Dn]."""
    ds = [float(d) for d in dimensiones]
    if len(ds) < 2:
        return []
    resultados: list[dict] = []
    for i in range(len(ds)):
        # Azotea: no aplica criterio de irregularidad geometrica vertical (Tabla 8).
        if i == len(ds) - 1:
            resultados.append(
                {
                    "piso": i + 1,
                    "dim": ds[i],
                    "existe": False,
                    "ratio": None,
                    "aplica": False,
                }
            )
            continue
        existe = False
        ratio = None
        if i > 0 and ds[i - 1] > 0:
            r = ds[i] / ds[i - 1]
            if r > 1.3:
                existe = True
            ratio = round(r, 4)
        # No comparar con azotea (ultimo piso).
        if i < len(ds) - 2 and ds[i + 1] > 0:
            r = ds[i] / ds[i + 1]
            if r > 1.3:
                existe = True
            ratio = round(r if ratio is None else max(ratio, r), 4)
        resultados.append(
            {
                "piso": i + 1,
                "dim": ds[i],
                "existe": existe,
                "ratio": ratio,
                "aplica": True,
            }
        )
    return resultados
