"""Datos ausentes no cumplen; el escalamiento conserva su funcionamiento calculado."""
from unittest.mock import patch

import pandas as pd
import pytest

from axis.sismico import etapa3_analisis as e3
from axis.sismico.cortante_minima import cortante_cumple_umbral, evaluar_cortante_minima
from axis.sismico.salida_pasos_2026 import paso14_cortante_minima, _ascii_plot_sa


def basales(x=100., y=100.):
    return {"cortante_basal_x": x, "cortante_basal_y": y}


@pytest.mark.parametrize("valor", [None, 0, float("nan"), float("inf"), "invalido"])
@pytest.mark.parametrize("lado", ["estatico", "dinamico"])
def test_cortante_no_disponible_o_nulo_no_es_cumplimiento(valor, lado):
    est, din = basales(), basales(60, 60)
    (est if lado == "estatico" else din)["cortante_basal_x"] = valor
    resultado = evaluar_cortante_minima(est, din, None)["x"]
    assert resultado["estado"] == "sin_verificar"
    assert resultado["cumple_con_escalar"] is None
    assert resultado["factor_escala"] is None
    assert "No se puede verificar" in paso14_cortante_minima("X", resultado, None)


def test_escalamiento_sigue_siendo_calculado_y_no_se_aplica_a_las_entradas():
    est, din = basales(), basales(60, 60)
    resultado = evaluar_cortante_minima(est, din, None)["x"]
    assert resultado["requiere_escalar"] is True
    assert resultado["factor_escala"] == pytest.approx(80 / 60)
    assert resultado["cortante_dinamico_escalado"] == 80
    assert resultado["cumple_sin_escalar"] is False
    assert resultado["cumple_con_escalar"] is True
    assert din == basales(60, 60)
    texto = paso14_cortante_minima("X", resultado, None)
    assert "gamma = 1.333" in texto


def test_sin_tabla_muestra_no_verificable():
    with patch.object(e3, "get_table", return_value=None):
        r = e3.verificar_cortante_minima_etabs(log=False)
    assert r["x"]["estado"] == r["y"]["estado"] == "sin_verificar"
    assert "No se puede verificar" in paso14_cortante_minima("X", None, None)


def test_filas_basales_duplicadas_o_ausentes_no_se_suman_como_cero():
    filas = [{"Story": "Story1", "Location": "Bottom", "OutputCase": c, "VX": v, "VY": v}
             for c, v in (("SISMOX", 100), ("SPX", 60), ("SISMOY", 100), ("SPY", 60))]
    filas.append(filas[0].copy())
    with patch.object(e3, "get_table", return_value=pd.DataFrame(filas)):
        r = e3.verificar_cortante_minima_etabs(log=False)
    assert r["x"]["estado"] == "sin_verificar"
    assert r["y"]["estado"] == "verificado"


def test_helper_no_acepta_basal_cero_como_cumplimiento():
    assert cortante_cumple_umbral(0, 0, .8) is False
    assert cortante_cumple_umbral(float("nan"), 100, .8) is False


def test_grafico_rotula_aceleracion_en_metros_por_segundo_cuadrado():
    filas = [{"T": 0, "Sa": .7}, {"T": .3, "Sa": 1.7337}, {"T": 2, "Sa": .1}]
    copia = [dict(f) for f in filas]
    texto = _ascii_plot_sa(filas)
    assert "Sa (m/s²)" in texto
    assert "Sa (g)" not in texto
    assert "1.73" in texto
    assert filas == copia
