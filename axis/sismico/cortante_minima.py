"""Cortante minimo y escalamiento calculado; no modifica el modelo ETABS."""
import math


UMBRAL_CORTANTE_MINIMA_REGULAR = 0.80
UMBRAL_CORTANTE_MINIMA_IRREGULAR = 0.90
DECIMALES_CORTANTE_TN = 2


def cortante_minima_requerida(abs_estatico, umbral):
    return round(umbral * abs(abs_estatico), DECIMALES_CORTANTE_TN)


def cortante_cumple_umbral(abs_dinamico, abs_estatico, umbral):
    valores = (abs_dinamico, abs_estatico, umbral)
    if not all(v is not None and math.isfinite(v) for v in valores) or abs(abs_estatico) <= 0:
        return False
    return round(abs(abs_dinamico), DECIMALES_CORTANTE_TN) >= cortante_minima_requerida(abs_estatico, umbral)


def _numero(valor):
    try:
        numero = float(valor)
        return numero if math.isfinite(numero) else None
    except (ValueError, TypeError):
        return None


def evaluar_cortante_minima(basal_est, basal_din, tablas, ia=1.0, ip=1.0):
    irregular = any(abs(float(v) - 1) > 1e-6 for v in (ia, ip))
    umbral = UMBRAL_CORTANTE_MINIMA_IRREGULAR if irregular else UMBRAL_CORTANTE_MINIMA_REGULAR
    resultado = {}
    for eje, caso, columna in (("x", "SPX", "vx"), ("y", "SPY", "vy")):
        clave = "cortante_basal_" + eje
        est = _numero((basal_est or {}).get(clave))
        din = _numero((basal_din or {}).get(clave))
        tabla = (tablas or {}).get(caso)
        tabla_out = None
        if tabla is not None and {"story", "outputcase", columna}.issubset(tabla.columns):
            tabla_out = tabla[["story", "outputcase", columna]].copy()
            tabla_out.columns = ["Story", "OutputCase", columna.upper()]
        datos = {"estado": "sin_verificar", "motivo": "Falta un cortante basal válido, distinto de cero, en el nivel basal.",
                 "cortante_estatico": est, "cortante_dinamico": din, "umbral": umbral,
                 "ratio": None, "cortante_minima_requerida": None, "requiere_escalar": None,
                 "factor_escala": None, "cortante_dinamico_escalado": None, "ratio_escalado": None,
                 "cumple_sin_escalar": None, "cumple_con_escalar": None, "tabla": tabla_out}
        if est is not None and din is not None and abs(est) > 0 and abs(din) > 0:
            minimo = cortante_minima_requerida(est, umbral)
            cumple = cortante_cumple_umbral(din, est, umbral)
            gamma = minimo / abs(din) if not cumple else 1.0
            escalado = math.copysign(minimo, din) if not cumple else din
            datos.update(estado="verificado", motivo="", ratio=abs(din / est),
                         cortante_minima_requerida=minimo, requiere_escalar=not cumple, factor_escala=gamma,
                         cortante_dinamico_escalado=escalado, ratio_escalado=abs(escalado / est),
                         cumple_sin_escalar=cumple, cumple_con_escalar=cortante_cumple_umbral(escalado, est, umbral))
        resultado[eje] = datos
    return resultado
