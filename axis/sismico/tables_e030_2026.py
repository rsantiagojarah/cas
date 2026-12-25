"""Tables e030 2026: responsabilidad extraída del módulo tables_e030_2026."""

from __future__ import annotations
from typing import Any, Optional
from axis.sismico.site_data_2026 import DISTORSION_MAXIMA, FACTOR_R0, FACTOR_SUELO_S, FACTOR_USO, FACTOR_ZONA, PERIODOS_TP_TL


def obtener_z(zona: int) -> float:
    """Retorna el factor de zona Z para zona 1, 2, 3 o 4."""
    if zona not in FACTOR_ZONA:
        raise ValueError(f"Zona debe ser 1, 2, 3 o 4. Recibido: {zona}")
    return FACTOR_ZONA[zona]


def _interpolar(valor: float, x0: float, x1: float, y0: float, y1: float) -> float:
    if valor <= min(x0, x1):
        return y0 if x0 <= x1 else y1
    if valor >= max(x0, x1):
        return y1 if x0 <= x1 else y0
    return y0 + (valor - x0) * (y1 - y0) / (x1 - x0)


def _obtener_parametros_interpolados(
    perfil: str,
    zona: int,
    vs: Optional[float],
) -> tuple[Optional[float], Optional[float], Optional[float], list[str]]:
    advertencias: list[str] = []
    if perfil == "s2":
        if vs is None:
            advertencias.append("Perfil S2 sin Vs30: se adopta S mayor del intervalo, Tp=0.60 y Tl=2.00.")
            return FACTOR_SUELO_S[zona]["s2"], 0.60, 2.00, advertencias
        s_val = _interpolar(vs, 550.0, 350.0, 1.00, float(FACTOR_SUELO_S[zona]["s2"]))
        tp = _interpolar(vs, 550.0, 350.0, 0.40, 0.60)
        tl = _interpolar(vs, 550.0, 350.0, 2.50, 2.00)
        return s_val, tp, tl, advertencias
    if perfil == "s3":
        if vs is None:
            advertencias.append("Perfil S3 sin Vs30: se adopta S mayor del intervalo, Tp=0.90 y Tl=1.60.")
            return FACTOR_SUELO_S[zona]["s3"], 0.90, 1.60, advertencias
        s_bajo = 1.10 if zona == 4 else float(FACTOR_SUELO_S[zona]["s2"])
        s_val = _interpolar(vs, 350.0, 200.0, s_bajo, float(FACTOR_SUELO_S[zona]["s3"]))
        tp = _interpolar(vs, 350.0, 200.0, 0.60, 0.90)
        tl = _interpolar(vs, 350.0, 200.0, 2.00, 1.60)
        return s_val, tp, tl, advertencias
    valores = PERIODOS_TP_TL[perfil]
    return FACTOR_SUELO_S[zona].get(perfil), valores["tp"], valores["tl"], advertencias


def obtener_parametros_sitio(
    perfil: str,
    zona: int,
    vs: Optional[float] = None,
) -> dict[str, Any]:
    """
    Retorna S, Tp, Tl y metadatos normativos.
    - S5 requiere estudio especial.
    - Z4 + S4 requiere análisis de respuesta de sitio.
    - S2 y S3 interpolan S, Tp y Tl si se dispone de Vs30.
    """
    clave = perfil.strip().lower()
    if clave not in PERIODOS_TP_TL:
        raise ValueError(f"Perfil debe ser s0, s1, s2, s3, s4 o s5. Recibido: {perfil}")
    if zona not in FACTOR_SUELO_S:
        raise ValueError(f"Zona debe ser 1, 2, 3 o 4. Recibido: {zona}")

    advertencias: list[str] = []
    requiere_estudio = False
    estado = "ok"

    if clave == "s5":
        requiere_estudio = True
        estado = "requiere_estudio_especial"
        advertencias.append("Perfil S5 requiere tratamiento especial; no se puede cerrar el cálculo con la información actual.")
        return {"s": None, "tp": None, "tl": None, "advertencias": advertencias, "requiere_estudio": True, "estado": estado}

    s_val, tp, tl, advert_interp = _obtener_parametros_interpolados(clave, zona, vs)
    advertencias.extend(advert_interp)

    if clave == "s4" and zona == 4:
        requiere_estudio = True
        estado = "requiere_respuesta_sitio"
        advertencias.append("Zona 4 + perfil S4 requiere análisis de respuesta de sitio; no se asigna S automáticamente.")
        s_val = None

    return {
        "s": s_val,
        "tp": tp,
        "tl": tl,
        "advertencias": advertencias,
        "requiere_estudio": requiere_estudio,
        "estado": estado,
    }


def obtener_u(categoria: str) -> float:
    """Retorna el factor de uso U para categoría A, B o C. D queda pendiente de verificación."""
    letra = categoria.strip().upper()
    if letra == "D":
        raise ValueError("Categoría D: valor normativo no verificable en la fuente disponible.")
    if letra not in FACTOR_USO:
        raise ValueError(f"Categoría debe ser A, B, C o D. Recibido: {categoria}")
    return FACTOR_USO[letra]


def obtener_r0(sistema: str) -> float:
    """Retorna R0 para el sistema estructural indicado."""
    clave = sistema.strip().lower()
    if clave not in FACTOR_R0:
        raise ValueError(f"Sistema debe ser uno de {list(FACTOR_R0)}. Recibido: {sistema}")
    return FACTOR_R0[clave]


def obtener_distorsion_maxima(material: str) -> float:
    """Retorna distorsión máxima (Δ/h) según material predominante."""
    clave = material.strip().lower()
    if clave == "albañileria":
        clave = "albanileria"
    if clave not in DISTORSION_MAXIMA:
        raise ValueError(f"Material debe ser uno de {list(DISTORSION_MAXIMA)}. Recibido: {material}")
    return DISTORSION_MAXIMA[clave]


from axis.sismico.site_data_2026 import (
    FACTOR_ZONA,
    FACTOR_SUELO_S,
    PERIODOS_TP_TL,
    FACTOR_USO,
    FACTOR_R0,
    DISTORSION_MAXIMA,
    TABLA_ZONA,
    TABLA_PERFIL_DESC,
    TABLA_FACTOR_SUELO_S,
    TABLA_PERIODOS_TP_TL,
    TABLA_PERFIL_STPTL,
    TABLA_CATEGORIA,
    TABLA_SISTEMA,
    TABLA_CLASIFICACION,
    TABLA_MATERIAL_DISTORSION,
)  # public table constants
