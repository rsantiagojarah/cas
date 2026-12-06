"""Periodos y masa participante filtrados por el caso modal de cada direccion."""
import numpy as np
import pandas as pd


TABLA_MODAL = "Modal Participating Mass Ratios"
TABLA_PERIODOS = "Modal Periods And Frequencies"


def _normalizar(tabla):
    if tabla is None:
        return pd.DataFrame()
    df = tabla.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    return df.reset_index(drop=True)


def _seleccionar(df, caso):
    if not caso or "case" not in df:
        return df.iloc[:0].copy()
    return df[df["case"].astype(str).str.strip().str.casefold().eq(caso.casefold())].copy()


def periodos_desde_tablas(leer_tabla, casos, log=True):
    df = _normalizar(leer_tabla(TABLA_MODAL, log=log, alternate_names=["Modal Participating Mass Ratio"]))
    periodos = _normalizar(leer_tabla(TABLA_PERIODOS, log=log))
    resultado = {"tabla_case_period": None, "tabla_modal_periods": None,
                 "tablas_case_period": {}, "tablas_modal_periods": {}, "motivos": {}}
    elegidas = []
    for eje in ("x", "y"):
        caso = casos.get(eje)
        seleccion = _seleccionar(df, caso)
        resultado[f"caso_modal_{eje}"] = caso
        resultado[f"periodo_{eje}"] = None
        resultado["tablas_case_period"][eje] = None
        resultado["tablas_modal_periods"][eje] = None
        requerido = {"case", "period", "u" + eje}
        if seleccion.empty or not requerido.issubset(seleccion.columns):
            resultado["motivos"][eje] = f"Sin datos del caso modal asociado a SP{eje.upper()}: {caso or 'no identificado'}."
            continue
        for c in ("period", "u" + eje):
            seleccion[c] = pd.to_numeric(seleccion[c], errors="coerce")
        numeros = seleccion[["period", "u" + eje]].to_numpy(float)
        if (not np.isfinite(numeros).all() or (numeros[:, 0] <= 0).any()
                or (numeros[:, 1] < 0).any() or not (numeros[:, 1] > 0).any()):
            resultado["motivos"][eje] = f"Datos modales no validos en {caso}."
            continue
        indice = seleccion["u" + eje].idxmax()
        resultado[f"periodo_{eje}"] = float(seleccion.loc[indice, "period"])
        resultado["tablas_case_period"][eje] = seleccion[["case", "period"]].copy()
        tabla_periodos = _seleccionar(periodos, caso)
        resultado["tablas_modal_periods"][eje] = tabla_periodos if not tabla_periodos.empty else None
        elegidas.append(seleccion[["case", "period"]])
    if elegidas:
        resultado["tabla_case_period"] = pd.concat(elegidas).drop_duplicates().reset_index(drop=True)
        casos_validos = [casos[e] for e in ("x", "y") if resultado[f"periodo_{e}"] is not None]
        tablas = [_seleccionar(periodos, c) for c in casos_validos]
        tabla = pd.concat(tablas).drop_duplicates() if tablas else pd.DataFrame()
        resultado["tabla_modal_periods"] = tabla if not tabla.empty else None
    return resultado


def masa_desde_tablas(leer_tabla, casos, log=True):
    df = _normalizar(leer_tabla(TABLA_MODAL, log=log, alternate_names=["Modal Participating Mass Ratio"]))
    columnas = ["case", "period", "ux", "uy", "uz", "sumux", "sumuy", "sumuz"]
    resultado = {"tabla": None, "tablas": {}, "motivos": {}}
    elegidas = []
    for eje in ("x", "y"):
        caso = casos.get(eje)
        seleccion = _seleccionar(df, caso)
        resultado[f"caso_modal_{eje}"] = caso
        resultado[f"cumple_90_{eje}"] = None
        resultado["tablas"][eje] = None
        if seleccion.empty or not set(columnas).issubset(seleccion.columns):
            resultado["motivos"][eje] = f"Sin masa participante del caso modal asociado a SP{eje.upper()}: {caso or 'no identificado'}."
            continue
        acumulados = pd.to_numeric(seleccion["sumu" + eje], errors="coerce")
        if not np.isfinite(acumulados).all() or not acumulados.between(0, 1).all():
            resultado["motivos"][eje] = f"Masa participante no valida en {caso}."
            continue
        resultado[f"cumple_90_{eje}"] = bool(acumulados.max() >= 0.90)
        resultado["tablas"][eje] = seleccion[columnas].copy()
        elegidas.append(seleccion[columnas])
    if elegidas:
        resultado["tabla"] = pd.concat(elegidas).drop_duplicates().reset_index(drop=True)
    return resultado
