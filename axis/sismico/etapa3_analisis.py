"""
Etapa 3 – Análisis estructural E.030.
Periodo fundamental, masa participante, peso, story forces y cortante mínima (ETABS).
"""

from __future__ import annotations

from typing import Optional, Any

import pandas as pd

from axis.data.etabs_table_reader import get_table
from axis.data.etabs_modal import obtener_casos_modales
from axis.sismico.modal_analisis import periodos_desde_tablas, masa_desde_tablas
from axis.sismico.cortante_minima import (
    cortante_minima_requerida, cortante_cumple_umbral, evaluar_cortante_minima,
    UMBRAL_CORTANTE_MINIMA_REGULAR, UMBRAL_CORTANTE_MINIMA_IRREGULAR, DECIMALES_CORTANTE_TN,
)

NOMBRE_TABLA_MODAL = "Modal Participating Mass Ratios"
NOMBRE_TABLA_MODAL_PERIODS = "Modal Periods And Frequencies"
NOMBRE_TABLA_MASA = "Mass Summary by Story"
NOMBRE_TABLA_STORY_FORCES = "Story Forces"
NOMBRE_TABLA_BASE_REACTIONS = "Base Reactions"
GRAVEDAD = 9.80665
UMBRAL_MASA_PARTICIPANTE = 0.90
def _normalizar_columnas(df: pd.DataFrame) -> pd.DataFrame:
    """Estandariza nombres de columnas a minúsculas sin espacios extra."""
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    return df


def periodo_fundamental_etabs(log: bool = True) -> Optional[dict[str, Any]]:
    """Periodo dominante usando el caso modal asociado a SPX y SPY, respectivamente."""
    return periodos_desde_tablas(get_table, obtener_casos_modales(log=log), log=log)


def masa_participante_etabs(log: bool = True) -> Optional[dict[str, Any]]:
    """Masa participante exclusivamente del caso modal de cada direccion."""
    return masa_desde_tablas(get_table, obtener_casos_modales(log=log), log=log)


def peso_edificio_etabs(log: bool = True, use_cache: bool = True) -> Optional[pd.DataFrame]:
    """
    'Mass Summary by Story': todos los pisos excepto base; Peso X = UX*9.80665, Peso Y = UY*9.80665.
    Salida: Story, Peso X, Peso Y (sin UX, UY).
    """
    df = get_table(NOMBRE_TABLA_MASA, log=log, use_cache=use_cache)
    if df is None or df.empty:
        return None
    df = _normalizar_columnas(df)
    if "story" not in df.columns or "ux" not in df.columns or "uy" not in df.columns:
        if log:
            print("⚠ Mass Summary sin columnas story, ux, uy")
        return None
    df = df[df["story"].astype(str).str.lower() != "base"].copy()
    df["ux"] = pd.to_numeric(df["ux"], errors="coerce")
    df["uy"] = pd.to_numeric(df["uy"], errors="coerce")
    df["Peso X"] = df["ux"] * GRAVEDAD
    df["Peso Y"] = df["uy"] * GRAVEDAD
    return df[["story", "Peso X", "Peso Y"]].copy()


def _get_story_forces_df(log: bool = True) -> Optional[pd.DataFrame]:
    """Lee la tabla Story Forces una sola vez (la caché en get_table evita relecturas)."""
    df = get_table(NOMBRE_TABLA_STORY_FORCES, log=log)
    if df is None or df.empty:
        return None
    return _normalizar_columnas(df)


def _filtrar_story_forces(
    df: pd.DataFrame,
    output_case: str,
    col_force: str,
) -> Optional[pd.DataFrame]:
    """Filtra un DataFrame de Story Forces ya cargado por OutputCase y Location=Bottom."""
    if not {"story", "outputcase", "location", col_force}.issubset(df.columns):
        return None
    filtrado = df[
        (df["outputcase"].astype(str).str.upper() == output_case.upper())
        & (df["location"].astype(str).str.lower() == "bottom")
    ].copy()
    cols = [c for c in ["story", "outputcase", col_force] if c in df.columns]
    return filtrado[cols].copy() if cols else None


def story_forces_estatico_etabs(log: bool = True) -> Optional[dict[str, pd.DataFrame]]:
    """
    Story Forces: SISMOX/Location=Bottom -> Story, OutputCase, VX;
    SISMOY/Bottom -> Story, OutputCase, VY.
    """
    df = _get_story_forces_df(log=log)
    if df is None:
        return None
    dx = _filtrar_story_forces(df, "SISMOX", "vx")
    dy = _filtrar_story_forces(df, "SISMOY", "vy")
    if dx is None and dy is None:
        return None
    return {"SISMOX": dx, "SISMOY": dy}


def _basal_from_df(
    df: Optional[pd.DataFrame],
    col: str,
    story_name: str,
) -> Optional[float]:
    """Extrae cortante basal de un DataFrame de Story Forces filtrado."""
    if df is None or df.empty or not {"story", col}.issubset(df.columns):
        return None
    filt = df[df["story"].astype(str).str.strip().str.casefold() == story_name.casefold()]
    if len(filt) != 1:
        return None
    valor = pd.to_numeric(filt[col], errors="coerce").iloc[0]
    return float(valor) if pd.notna(valor) and float("-inf") < valor < float("inf") else None


def cortante_basal_paso10_etabs(
    story_name: str = "Story1",
    log: bool = True,
) -> Optional[dict[str, Optional[float]]]:
    """
    Cortante basal del Paso 10 (análisis estático): Story Forces, SISMOX/SISMOY, Location=Bottom.
    """
    df = _get_story_forces_df(log=log)
    if df is None:
        return None
    dx = _filtrar_story_forces(df, "SISMOX", "vx")
    dy = _filtrar_story_forces(df, "SISMOY", "vy")
    if dx is None or dy is None:
        return None
    return {
        "cortante_basal_x": _basal_from_df(dx, "vx", story_name),
        "cortante_basal_y": _basal_from_df(dy, "vy", story_name),
    }


def story_forces_dinamico_etabs(log: bool = True) -> Optional[dict[str, pd.DataFrame]]:
    """
    Story Forces: SPX/Bottom -> Story, OutputCase, VX; SPY/Bottom -> Story, OutputCase, VY.
    """
    df = _get_story_forces_df(log=log)
    if df is None:
        return None
    dx = _filtrar_story_forces(df, "SPX", "vx")
    dy = _filtrar_story_forces(df, "SPY", "vy")
    if dx is None and dy is None:
        return None
    return {"SPX": dx, "SPY": dy}


def cortante_basal_dinamico_etabs(
    story_name: str = "Story1",
    log: bool = True,
) -> Optional[dict[str, Optional[float]]]:
    """
    Cortante basal dinámica desde Story Forces (SPX/SPY, Location=Bottom).
    """
    df = _get_story_forces_df(log=log)
    if df is None:
        return None
    dx = _filtrar_story_forces(df, "SPX", "vx")
    dy = _filtrar_story_forces(df, "SPY", "vy")
    if dx is None or dy is None:
        return None
    return {
        "cortante_basal_x": _basal_from_df(dx, "vx", story_name),
        "cortante_basal_y": _basal_from_df(dy, "vy", story_name),
    }


def verificar_cortante_minima_etabs(log: bool = True, ia: float = 1.0, ip: float = 1.0, *, story_name="Story1") -> dict[str, Any]:
    """Calcula el factor de escala; deja sin verificar los basales ausentes o nulos."""
    result = evaluar_cortante_minima(
        cortante_basal_paso10_etabs(story_name=story_name, log=log), cortante_basal_dinamico_etabs(story_name=story_name, log=log),
        story_forces_dinamico_etabs(log=log), ia=ia, ip=ip,
    )
    for data in result.values():
        data["piso_basal"] = story_name
    return result
