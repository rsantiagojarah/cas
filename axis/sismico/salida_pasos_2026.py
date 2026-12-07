"""
Genera la salida por pasos del análisis sísmico E.030.
Cada función retorna el texto/tablas para un paso.
Reglas: <=200 líneas, <=150 chars por línea.
"""

from __future__ import annotations

from typing import Optional, Any

import pandas as pd
from axis.sismico.salida_analisis import (
    _ascii_plot_sa,
    paso13_espectro,
    paso14_cortante_minima,
    paso15_hipotesis,
)

from axis.presentation.tables import format_table
from axis.presentation.colors import heading, arrow, ok, fail, table_label, dim, bold
from axis.sismico.tables_e030_2026 import (
    TABLA_ZONA,
    TABLA_PERFIL_DESC,
    TABLA_FACTOR_SUELO_S,
    TABLA_PERIODOS_TP_TL,
    TABLA_CATEGORIA,
    TABLA_SISTEMA,
    TABLA_CLASIFICACION,
    TABLA_MATERIAL_DISTORSION,
)


def _df_a_filas(df: Optional[pd.DataFrame]) -> list[dict]:
    if df is None or df.empty:
        return []
    return df.to_dict("records")


def paso1_zona(zona: int, z: float) -> str:
    """Paso 1: Tabla zona sísmica + factor Z usado."""
    salida = heading("1 - Factor de Zona Sismica (Z)\n")
    salida += table_label("Tabla - Zona Sismica | Factor de Zona (Z):\n") + format_table(TABLA_ZONA)
    salida += "\n\n" + arrow(f"Zona ingresada: {zona} | Factor Z tomado: {z}")
    return salida


def paso2_perfil_desc(perfil: str) -> str:
    """Paso 2: Tabla perfil (descripción) + factor suelo usado."""
    salida = heading("2 - Factor de Suelo (S) - Perfil\n")
    salida += table_label("Tabla N° 2 - Perfil | Descripcion | Vs (m/s) | N60 | Su (kPa):\n") + format_table(TABLA_PERFIL_DESC)
    salida += "\n\n" + arrow(f"Perfil ingresado: {perfil.upper()}")
    return salida


def paso3_perfil_stptl(zona: int, perfil: str, s_val: Any, tp: Any, tl: Any) -> str:
    """Paso 3: Tablas N° 4 (Factor S) y N° 5 (Tp, Tl) + valores usados."""
    salida = heading("3 - Parametros de sitio S, Tp, Tl\n")
    salida += table_label("Tabla N° 4 - Factor de Suelo S (Zona x Perfil):\n") + format_table(TABLA_FACTOR_SUELO_S)
    salida += "\n" + table_label("Tabla N° 5 - Períodos Tp y Tl (s):\n") + format_table(TABLA_PERIODOS_TP_TL)
    salida += "\n\n" + arrow(f"Zona {zona}, Perfil {perfil.upper()}: S={s_val}, Tp={tp} s, Tl={tl} s")
    salida += "\n" + dim("* En S2 y S3, S, Tp y Tl se interpolan con Vs30; sin Vs30 se usa el extremo conservador.")
    return salida


def paso4_categoria_c_spectrum(categoria: str, u: float, filas_ct: list[dict]) -> str:
    """Paso 4: Tabla categoría + U usado (sin tabla C vs T)."""
    salida = heading("4 - Categoria y espectro C vs T\n")
    salida += table_label("Tabla - Categoria | Tipo | U:\n") + format_table(TABLA_CATEGORIA)
    salida += "\n\n" + arrow(f"Categoria ingresada: {categoria} | Factor U tomado: {u}\n")
    salida += dim("Tabla N° 6: C=1+7.5(T/Tp), C=2.5, C=2.5(Tp/T), C=2.5(Tp*Tl/T^2), según el tramo de T.\n")
    return salida


def paso6_sistema(r0: float) -> str:
    """Paso 6: Tabla sistema estructural + R0 usado."""
    salida = heading("5 - Factor de reduccion R0\n")
    salida += table_label("Tabla - Sistema Estructural | R0:\n") + format_table(TABLA_SISTEMA)
    salida += "\n\n" + arrow(f"R0 tomado: {r0}")
    return salida


def paso7_irregularidad(ia: float, ip: float) -> str:
    """Paso 7: Tabla factores de irregularidad Ia, Ip."""
    salida = heading("6 - Factores de irregularidad\n")
    tabla = [{"Factor": "Ia (altura)", "Valor": ia}, {"Factor": "Ip (planta)", "Valor": ip}]
    salida += table_label("Tabla - Factores:\n") + format_table(tabla)
    return salida


def paso8_coeficiente_r(r0: float, ia: float, ip: float, r: float) -> str:
    """Paso 8: Cálculo R = R0 * Ia * Ip."""
    salida = heading("7 - Coeficiente de Reduccion R\n")
    salida += bold(f"R = R0 * Ia * Ip = {r0} * {ia} * {ip} = {r}")
    return salida


def paso9_periodo(
    sentido: str,
    periodo: Optional[float],
    tabla_etabs: Optional[pd.DataFrame],
    tabla_modal_periods: Optional[pd.DataFrame],
) -> str:
    """Paso 9: Periodo fundamental + (opcional) tabla Modal Periods And Frequencies."""
    salida = heading(f"8 - Periodo fundamental (sentido {sentido})\n")
    if periodo is None:
        salida += "No se puede verificar: sin datos del caso modal asociado.\n"
    else:
        salida += arrow(f"Periodo T tomado: {periodo:.4f} s\n")
    # Ya no se muestra la tabla Case/Period para no saturar la salida CLI.
    if tabla_modal_periods is not None and not tabla_modal_periods.empty:
        salida += "\n" + table_label("Tabla ETABS - Modal Periods And Frequencies:\n")
        salida += format_table(_df_a_filas(tabla_modal_periods))
    return salida


def paso10_masa(sentido: str, tabla: Optional[pd.DataFrame], cumple: bool) -> str:
    """Paso 10: Tabla % masa participante."""
    salida = heading(f"9 - Porcentaje masa participante (sentido {sentido})\n")
    if tabla is not None and not tabla.empty:
        salida += table_label("Tabla - Case, Period, UX, UY, UZ, SumUX, SumUY, SumUZ:\n")
        salida += format_table(_df_a_filas(tabla))
        val = ok("Si") if cumple else fail("No")
        salida += "\n" + arrow(f"Cumple >= 90%: {val}")
    else:
        salida += dim("(Requiere ETABS)")
    return salida


def paso11_peso(tabla: Optional[pd.DataFrame]) -> str:
    """Paso 11: Tabla estimación peso (Story, Peso X, Peso Y)."""
    salida = heading("10 - Estimacion de Peso de la edificacion\n")
    if tabla is not None and not tabla.empty:
        salida += table_label("Tabla - Story | Peso X | Peso Y:\n") + format_table(_df_a_filas(tabla))
    else:
        salida += dim("(Requiere ETABS Mass Summary by Story)")
    return salida


def paso12_estatico(sentido: str, tabla: Optional[pd.DataFrame]) -> str:
    """Paso 12: Tabla análisis estático (Story Forces SISMOX o SISMOY)."""
    caso = "SISMOX" if sentido.upper() == "X" else "SISMOY"
    col = "VX" if sentido.upper() == "X" else "VY"
    salida = heading(f"11 - Analisis estatico (sentido {sentido})\n")
    salida += table_label(f"Tabla - Story Forces OutputCase={caso} Location=Bottom ({col}):\n")
    if tabla is not None and not tabla.empty:
        salida += format_table(_df_a_filas(tabla))
    else:
        salida += dim("(Requiere ETABS)")
    return salida


def paso12_dinamico(sentido: str, tabla: Optional[pd.DataFrame]) -> str:
    """Paso 12: Tabla análisis dinámico (Story Forces SPX o SPY)."""
    caso = "SPX" if sentido.upper() == "X" else "SPY"
    col = "VX" if sentido.upper() == "X" else "VY"
    salida = heading(f"12 - Analisis dinamico (sentido {sentido})\n")
    salida += table_label(f"Tabla - Story Forces OutputCase={caso} Location=Bottom ({col}):\n")
    if tabla is not None and not tabla.empty:
        salida += format_table(_df_a_filas(tabla))
    else:
        salida += dim("(Requiere ETABS)")
    return salida


def paso16_distorsion(
    sentido: str,
    material: str,
    drift_max: float,
    r_usado: float,
    tabla_drift: Optional[pd.DataFrame],
    tabla_verif: Optional[pd.DataFrame],
    cumple: bool,
) -> str:
    """Paso 16: Distorsión admisible - tablas."""
    salida = heading(f"16 - Distorsion admisible (sentido {sentido})\n")
    salida += table_label("Tabla - Material | Distorsion Max (d/h):\n") + format_table(TABLA_MATERIAL_DISTORSION)
    salida += "\n" + arrow(f"Material: {material} | R usado: {bold(str(r_usado))} (R0*Ia*Ip) | Distorsion max: {drift_max}\n")
    if tabla_drift is not None and not tabla_drift.empty:
        salida += "\n" + table_label("Tabla - Story Drifts:\n") + format_table(_df_a_filas(tabla_drift))
    if tabla_verif is not None and not tabla_verif.empty:
        salida += "\n" + table_label("Tabla - Verificacion (Drift*factor*R vs admisible):\n")
        salida += format_table(_df_a_filas(tabla_verif))
    val = ok("Si") if cumple else fail("No")
    salida += "\n" + arrow(f"Cumple: {val}")
    return salida
