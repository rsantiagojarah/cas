"""
Orquestación del análisis sísmico E.030 usando una DataSource.
Centraliza la obtención de datos y escritura de CSVs (DRY, testeable).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from axis.data.source import DataSource
from axis.sismico.sistema_clasificacion import verificar_r0
from axis.core.exceptions import InvalidInput
from axis.sismico.etapa2_edificio import coeficiente_reduccion_r
from axis.sismico.etapa1_peligro_2026 import tabla_c_vs_t
from axis.sismico.tables_e030_2026 import obtener_z, obtener_parametros_sitio, obtener_u
from axis.core.database import write_results_csv


def ejecutar_pasos_con_fuente(
    source: DataSource,
    sentido: str,
    zona: int,
    categoria: str,
    perfil: str,
    r0: float,
    ia: float,
    ip: float,
    material: str,
    log: bool = False,
) -> dict[str, Any]:
    """
    Obtiene de la fuente todos los datos necesarios para los pasos E.030.
    Retorna un dict con: periodo, tbl_per, tbl_modal, cumple_masa, tbl_masa,
    df_peso, tbl_est, tbl_din, cort, datos_cort, cl, dr, r, k.
    """
    r = coeficiente_reduccion_r(r0, ia, ip)
    # Según E.030 Art. 31: si Ia o Ip son distintos de 1,
    # la edificación se considera irregular para la verificación
    # de desplazamientos laterales.
    irregular = (ia != 1.0) or (ip != 1.0)
    factor_drift = 0.85 if irregular else 0.75
    k = "x" if sentido == "X" else "y"

    res_per = source.get_periodo_fundamental(log=log)
    periodo = (res_per["periodo_x"] if sentido == "X" else res_per["periodo_y"]) if res_per else None
    tbl_per = res_per.get("tablas_case_period", {}).get(k, res_per.get("tabla_case_period")) if res_per else None
    tbl_modal = res_per.get("tablas_modal_periods", {}).get(k, res_per.get("tabla_modal_periods")) if res_per else None

    res_masa = source.get_masa_participante(log=log)
    cumple_masa = (
        (res_masa["cumple_90_x"] if sentido == "X" else res_masa["cumple_90_y"])
        if res_masa else False
    )
    tbl_masa = res_masa.get("tablas", {}).get(k, res_masa.get("tabla")) if res_masa else None

    df_peso = source.get_peso_edificio(log=log)

    est = source.get_story_forces_estatico(log=log)
    din = source.get_story_forces_dinamico(log=log)
    caso_est = "SISMOX" if sentido == "X" else "SISMOY"
    caso_din = "SPX" if sentido == "X" else "SPY"
    tbl_est = est.get(caso_est) if est else None
    tbl_din = din.get(caso_din) if din else None

    cort = source.get_cortante_minima(ia=ia, ip=ip, log=log)
    datos_cort = cort.get(k) if cort else None

    cl = source.get_clasificacion_sistema(log=log)
    verificacion = verificar_r0(cl, k, r0, material)
    dr = source.get_distorsion(r, material, factor_drift=factor_drift, log=log)

    return {
        "periodo": periodo,
        "tbl_per": tbl_per,
        "tbl_modal": tbl_modal,
        "cumple_masa": cumple_masa,
        "tbl_masa": tbl_masa,
        "df_peso": df_peso,
        "tbl_est": tbl_est,
        "tbl_din": tbl_din,
        "cort": cort,
        "datos_cort": datos_cort,
        "cl": cl,
        "verificacion_sistema": verificacion,
        "dr": dr,
        "r": r,
        "k": k,
        "factor_drift": factor_drift,
    }


def ejecutar_analisis_sismico(
    source: DataSource,
    sentido: str,
    zona: int,
    categoria: str,
    perfil: str,
    r0: float,
    ia: float,
    ip: float,
    material: str,
    path: Path,
    log: bool = False,
) -> dict[str, Any]:
    """
    Orquesta todo el análisis E.030: parámetros de sitio, escritura de CSVs
    y obtención de datos desde la fuente. Retorna un único dict con todo
    lo necesario para presentación (CLI) o reporte PDF.
    """
    context_reader = getattr(source, "get_model_context", None)
    context = context_reader() if context_reader else None
    z = obtener_z(zona)
    advertencias: list[str] = []
    params = obtener_parametros_sitio(perfil, zona)
    advertencias.extend(params.get("advertencias", []))
    if params.get("requiere_estudio") or params.get("tp") is None or params.get("s") is None:
        estado = params.get("estado", "requiere_estudio")
        if estado == "requiere_respuesta_sitio":
            raise InvalidInput("Zona 4 + perfil S4 requiere analisis de respuesta de sitio.")
        if perfil.strip().lower() == "s5":
            raise InvalidInput("Perfil S5 requiere tratamiento especial y no puede cerrarse con el flujo actual.")
        raise InvalidInput("El perfil de suelo requiere estudio o datos adicionales para cerrar el calculo.")
    tp, tl = params["tp"], params["tl"]
    s_val = params["s"]
    u = obtener_u(categoria)
    if categoria.strip().upper() in {"A", "B"} and zona == 4:
        advertencias.append(
            "Categoria A/B en zona 4: la verificacion de Ts por H/V no esta disponible en el flujo actual."
        )
    r = coeficiente_reduccion_r(r0, ia, ip)
    datos_ct = tabla_c_vs_t(tp, tl)
    g = 9.80665
    filas_ct = [{"T": round(t, 4), "C": round(c, 4)} for t, c in datos_ct]
    filas_espectro = [
        {"T": round(t, 4), "C": round(c, 4), "Sa": round((z * u * c * s_val / r) * g, 4)}
        for t, c in datos_ct
    ]
    write_results_csv(path, "sismo_peligro_espectro.csv", filas_ct)
    write_results_csv(path, "sismo_edificio.csv", [
        {"U": u, "R0": r0, "Ia": ia, "Ip": ip, "R": round(r, 4)}
    ])
    datos = ejecutar_pasos_con_fuente(
        source, sentido, zona, categoria, perfil, r0, ia, ip, material, log=log
    )
    verificacion = datos["verificacion_sistema"]
    if context_reader and context != context_reader():
        raise InvalidInput("El modelo ETABS cambió durante el análisis sísmico.")
    if verificacion["estado"] != "compatible":
        advertencias.append("Sistema/R0 " + verificacion["estado"] + ": " + "; ".join(verificacion["motivos"]))
    return {
        **datos,
        "model_context": context,
        "z": z,
        "u": u,
        "s_val": s_val,
        "tp": tp,
        "tl": tl,
        "filas_ct": filas_ct,
        "filas_espectro": filas_espectro,
        "path": path,
        "advertencias": advertencias,
        "estado_peligro": params.get("estado", "ok"),
    }
