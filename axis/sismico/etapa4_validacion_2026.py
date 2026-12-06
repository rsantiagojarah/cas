"""
Etapa 4 – Validación de la estructura E.030.
Clasificación del sistema (pórtico/dual/muros), distorsión admisible y separación.
"""

from __future__ import annotations

from typing import Optional, Any

import pandas as pd

from axis.data.etabs_table_reader import get_table
from axis.sismico.tables_e030_2026 import obtener_distorsion_maxima, DISTORSION_MAXIMA

from axis.sismico.sistema_estructural import clasificar_sistema_estructural_etabs
from axis.sismico.sistema_clasificacion import clasificar_porcentaje as _clasificar_porcentaje

NOMBRE_TABLA_STORY_DRIFTS = "Story Drifts"


def _normalizar_columnas(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    return df


def distorsion_admisible_etabs(
    r: float,
    material: str,
    factor_drift: float = 0.75,
    log: bool = True,
) -> Optional[dict[str, Any]]:
    """
    Story Drifts: SPX/Direction=X -> DriftX; SPY/Direction=Y -> DriftY.
    Usa R = R0*Ia*Ip. Drift ponderado = factor_drift * R * drift.
    - Edificación regular (Ia=1, Ip=1): factor_drift = 0.75.
    - Edificación irregular (Ia≠1 o Ip≠1): factor_drift = 0.85.
    Verifica que cada drift * (factor_drift*R) <= distorsión admisible del material.
    """
    df = get_table(
        NOMBRE_TABLA_STORY_DRIFTS,
        log=log,
        alternate_names=["Story Drift", "Drifts"],
    )
    if df is None or df.empty:
        return None
    df = _normalizar_columnas(df)
    drift_max_material = obtener_distorsion_maxima(material)
    resultado = {"drift_admisible": drift_max_material, "material": material, "r": r}
    df_x = df[
        (df["outputcase"].astype(str).str.upper() == "SPX")
        & (df["direction"].astype(str).str.upper() == "X")
    ].copy()
    df_y = df[
        (df["outputcase"].astype(str).str.upper() == "SPY")
        & (df["direction"].astype(str).str.upper() == "Y")
    ].copy()
    col_drift_x = "driftx" if "driftx" in df_x.columns else ("drift" if "drift" in df_x.columns else None)
    if col_drift_x and not df_x.empty:
        df_x[col_drift_x] = pd.to_numeric(df_x[col_drift_x], errors="coerce")
        df_x["drift_ponderado"] = df_x[col_drift_x] * factor_drift * r
        df_x["cumple"] = df_x["drift_ponderado"] <= drift_max_material
        tabla_x_display = df_x[["story", "outputcase", "direction", col_drift_x]].copy()
        tabla_x_display.columns = ["Story", "OutputCase", "Direction", "DriftX"]
        resultado["tabla_x"] = tabla_x_display
        verif_x = df_x[["story", "drift_ponderado"]].copy()
        verif_x["Distorsión_Admisible"] = drift_max_material
        verif_x["Cumple"] = df_x["cumple"]
        verif_x.columns = [
            "Story",
            f"Drift_ponderado\n({factor_drift:.2f}·R·Drift)",
            "Distorsión\nAdmisible",
            "Cumple",
        ]
        resultado["tabla_verificacion_x"] = verif_x
        resultado["cumple_x"] = bool(df_x["cumple"].all())
    else:
        resultado["tabla_x"] = None
        resultado["tabla_verificacion_x"] = None
        resultado["cumple_x"] = None
    col_drift_y = "drifty" if "drifty" in df_y.columns else ("drift" if "drift" in df_y.columns else None)
    if col_drift_y and not df_y.empty:
        df_y[col_drift_y] = pd.to_numeric(df_y[col_drift_y], errors="coerce")
        df_y["drift_ponderado"] = df_y[col_drift_y] * factor_drift * r
        df_y["cumple"] = df_y["drift_ponderado"] <= drift_max_material
        tabla_y_display = df_y[["story", "outputcase", "direction", col_drift_y]].copy()
        tabla_y_display.columns = ["Story", "OutputCase", "Direction", "DriftY"]
        resultado["tabla_y"] = tabla_y_display
        verif_y = df_y[["story", "drift_ponderado"]].copy()
        verif_y["Distorsión_Admisible"] = drift_max_material
        verif_y["Cumple"] = df_y["cumple"]
        verif_y.columns = [
            "Story",
            f"Drift_ponderado\n({factor_drift:.2f}·R·Drift)",
            "Distorsión\nAdmisible",
            "Cumple",
        ]
        resultado["tabla_verificacion_y"] = verif_y
        resultado["cumple_y"] = bool(df_y["cumple"].all())
    else:
        resultado["tabla_y"] = None
        resultado["tabla_verificacion_y"] = None
        resultado["cumple_y"] = None
    resultado["tabla_material"] = _tabla_distorsion_material_e030(material, drift_max_material)
    return resultado


def _tabla_distorsion_material_e030(material_usado: str, valor_usado: float) -> list[dict]:
    """Tabla E.030: Material Predominante | Distorsión Máxima Admisible (Δ/h) | En uso."""
    nombres = {
        "concreto_armado": "Concreto Armado",
        "acero": "Acero",
        "albanileria": "Albanileria",
        "albañileria": "Albanileria",
        "madera": "Madera",
        "concreto_ductilidad_limitada": "Concreto Armado con Muros de Ductilidad Limitada",
        "emdl": "Concreto Armado con Muros de Ductilidad Limitada",
    }
    filas = []
    for clave, valor in DISTORSION_MAXIMA.items():
        filas.append({
            "Material": nombres.get(clave, clave),
            "Distorsión Máxima Admisible (Δ/h)": valor,
            "En uso": "Sí" if clave == material_usado else "",
        })
    return filas


def separacion_edificios(
    altura_nivel_h: float,
    z: float | None = None,
    s: float | None = None,
    desplazamiento_edif_a: float = 0.0,
    desplazamiento_edif_b: float = 0.0,
) -> dict[str, Any]:
    """
    Paso 14 E.030 – Separación de edificios:
    - Norma actual: s = 0.02*Z*S*h >= 0.03 (m)
    - Compatibilidad: si no se recibe Z y S, se mantiene el cálculo antiguo s = 0.006*h
    - s >= 2/3 de la suma de los desplazamientos máximos de los edificios adyacentes (Δa + Δb)
    - El mayor de todos estos valores será el valor de s.
    Retorna dict con s_norma, s_adyacentes, s_final (m) y tabla para output.
    """
    advertencias: list[str] = []
    if z is not None and s is not None:
        s_norma = max(0.02 * z * s * altura_nivel_h, 0.03)
        criterio_norma = "s = 0.02·Z·S·h ≥ 0.03"
    else:
        s_norma = max(0.006 * altura_nivel_h, 0.03)
        criterio_norma = "Compatibilidad: s = 0.006·h ≥ 0.03"
        advertencias.append(
            "Resultado parcial no normativo 2026: faltan Z y S para aplicar s = 0.02·Z·S·h."
        )
    suma_despl = desplazamiento_edif_a + desplazamiento_edif_b
    s_adyacentes = (2.0 / 3.0) * suma_despl
    s_final = max(s_norma, s_adyacentes)
    return {
        "s_norma": s_norma,
        "s_adyacentes": s_adyacentes,
        "s_final": s_final,
        "h": altura_nivel_h,
        "z": z,
        "s": s,
        "despl_a": desplazamiento_edif_a,
        "despl_b": desplazamiento_edif_b,
        "advertencias": advertencias,
        "tabla": [
            {"Criterio": criterio_norma, "Valor s (m)": round(s_norma, 4)},
            {"Criterio": "s ≥ (2/3)·(Δa + Δb) adyacentes", "Valor s (m)": round(s_adyacentes, 4)},
            {"Criterio": "Separación mínima s (el mayor de todos)", "Valor s (m)": round(s_final, 4)},
        ],
    }
