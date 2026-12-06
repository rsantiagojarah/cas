"""Asociacion de SPX/SPY con su caso modal y aislamiento de resultados."""
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pandas as pd
import pytest

from axis.data.etabs_modal import obtener_casos_modales
from axis.sismico import etapa3_analisis as e3
from axis.sismico.modal_analisis import masa_desde_tablas, periodos_desde_tablas
from axis.sismico.flujo_sismo_2026 import ejecutar_pasos_con_fuente
from axis.sismico.salida_pasos_2026 import paso9_periodo


def tabla_modal():
    filas = []
    for caso, periodo, ux, uy, sx, sy in (("ModalX", .4, .6, .01, .85, .1),
                                       ("ModalY", .2, .1, .8, .3, .93),
                                       ("ModalAjeno", 9., .99, .99, 1., 1.),
                                       ("ModalX_extra", 8., 1., 1., 1., 1.)):
        filas.append(dict(Case=caso, Mode=1, Period=periodo, UX=ux, UY=uy, UZ=0,
                          SumUX=sx, SumUY=sy, SumUZ=0))
    return pd.DataFrame(filas)


def leer_tabla(nombre, **kwargs):
    return tabla_modal()


def test_periodos_y_masas_no_toman_maximos_de_casos_ajenos():
    casos = {"x": "ModalX", "y": "ModalY"}
    p = periodos_desde_tablas(leer_tabla, casos, log=False)
    m = masa_desde_tablas(leer_tabla, casos, log=False)
    assert p["periodo_x"] == .4
    assert p["periodo_y"] == .2
    assert m["cumple_90_x"] is False
    assert m["cumple_90_y"] is True
    assert set(p["tablas_modal_periods"]["x"]["case"]) == {"ModalX"}
    assert set(m["tablas"]["y"]["case"]) == {"ModalY"}
    assert "ModalAjeno" not in set(m["tabla"]["case"])


@pytest.mark.parametrize("caso", [None, "ModalInexistente"])
def test_caso_ausente_no_se_sustituye_por_otro(caso):
    casos = {"x": caso, "y": "ModalY"}
    p = periodos_desde_tablas(leer_tabla, casos, log=False)
    m = masa_desde_tablas(leer_tabla, casos, log=False)
    assert p["periodo_x"] is None
    assert m["cumple_90_x"] is None
    assert p["periodo_y"] == .2
    assert "No se puede verificar" in paso9_periodo("X", p["periodo_x"], None, None)


def test_periodo_no_valido_no_se_presenta_como_cero():
    df = tabla_modal()
    df.loc[df.Case == "ModalX", "Period"] = 0
    resultado = periodos_desde_tablas(lambda *args, **kw: df, {"x": "ModalX", "y": "ModalY"})
    assert resultado["periodo_x"] is None
    assert resultado["periodo_y"] == .2


def test_api_lee_caso_modal_de_cada_espectro_sin_cambiarlo():
    sap = Mock()
    sap.LoadCases.ResponseSpectrum.GetModalCase.side_effect = lambda c: [{"SPX": "ModalX", "SPY": "ModalY"}[c], 0]
    with patch("axis.data.etabs_modal.conectar_con_etabs", return_value=(sap, None, None)):
        assert obtener_casos_modales(False) == {"x": "ModalX", "y": "ModalY"}
    assert [c.args[0] for c in sap.LoadCases.ResponseSpectrum.GetModalCase.call_args_list] == ["SPX", "SPY"]
    sap.LoadCases.ResponseSpectrum.SetModalCase.assert_not_called()


def test_api_fallida_en_x_no_impide_verificar_y():
    sap = Mock()
    sap.LoadCases.ResponseSpectrum.GetModalCase.side_effect = lambda c: ["", 1] if c == "SPX" else ["ModalY", 0]
    with patch("axis.data.etabs_modal.conectar_con_etabs", return_value=(sap, None, None)):
        assert obtener_casos_modales(False) == {"x": None, "y": "ModalY"}


def test_funciones_publicas_consultan_la_asociacion_real():
    with patch.object(e3, "get_table", side_effect=leer_tabla), \
         patch.object(e3, "obtener_casos_modales", return_value={"x": "ModalX", "y": "ModalY"}):
        assert e3.periodo_fundamental_etabs(False)["periodo_x"] == .4
        assert e3.masa_participante_etabs(False)["cumple_90_x"] is False


def test_flujo_presenta_solo_las_tablas_de_la_direccion_solicitada():
    casos = {"x": "ModalX", "y": "ModalY"}
    fuente = SimpleNamespace(**{n: (lambda **kw: None) for n in (
        "get_peso_edificio", "get_story_forces_estatico", "get_story_forces_dinamico",
        "get_cortante_minima", "get_clasificacion_sistema")})
    fuente.get_periodo_fundamental = lambda **kw: periodos_desde_tablas(leer_tabla, casos, False)
    fuente.get_masa_participante = lambda **kw: masa_desde_tablas(leer_tabla, casos, False)
    fuente.get_distorsion = lambda *args, **kw: None
    resultado = ejecutar_pasos_con_fuente(fuente, "X", 4, "C", "s2", 7, 1, 1, "concreto_armado")
    assert resultado["periodo"] == .4
    assert resultado["cumple_masa"] is False
    assert set(resultado["tbl_modal"].case) == {"ModalX"}
    assert set(resultado["tbl_masa"].case) == {"ModalX"}
