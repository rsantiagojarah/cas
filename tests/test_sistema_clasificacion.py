"""Resultados falsos de muros, equilibrio y compatibilidad del R0."""
import copy

import numpy as np
import pandas as pd
import pytest

from axis.sismico.sistema_clasificacion import clasificar_porcentaje, evaluar_reparto, verificar_r0
from axis.sismico.sistema_estructural import clasificar_datos_sistema
from axis.sismico.sistema_salida import paso15_sistema


def datos_simples():
    t = [0, 1, 0, 0, 0, 1, 1, 0, 0]
    return {"story": "Piso renombrado", "cota": 0, "tolerancia_z": 1e-6,
            "barras": {"1": {"i": [0, 0, 0], "j": [0, 0, 3], "matrix": t, "material": "concreto_armado"}},
            "muros": {"W": {"material": "concreto_armado"}}, "nudos": {"N": {"z": 0, "matrix": np.eye(3)}},
            "columnas": pd.DataFrame([{"UniqueName": "1", "OutputCase": c, "CaseType": "LinStatic",
                                      "Station": "0.0", "P": 0, "V2": v, "V3": v}
                                     for c, v in (("SISMOX", 38), ("SISMOY", 10))]),
            "fuerzas_muros": pd.DataFrame([{"UniqueName": "W", "ShellElm": "E", "Joint": "N",
                                           "OutputCase": c, "CaseType": "LinStatic", "F1": -v, "F2": -v, "F3": 0}
                                          for c, v in (("SISMOX", 62), ("SISMOY", 90))]),
            "story_forces": pd.DataFrame([{"story": "Piso renombrado", "outputcase": c, "casetype": "LinStatic",
                                           "location": "Bottom", "vx": -100, "vy": -100} for c in ("SISMOX", "SISMOY")])}


def test_reparto_estatico_con_piso_renombrado_y_station_decimal():
    r = clasificar_datos_sistema(datos_simples())
    assert r["sistema_x"] == "dual"
    assert r["porcentaje_muros_x"] == pytest.approx(62)
    assert r["sistema_y"] == "muros_estructurales"


@pytest.mark.parametrize("cambio", ["station", "basal", "caso", "fuerza", "duplicado", "equilibrio", "modal"])
def test_datos_invalidos_dejan_pendiente_y_no_cien_por_ciento_muros(cambio):
    d = datos_simples()
    if cambio == "station": d["columnas"] = d["columnas"].drop(columns="Station")
    if cambio == "basal": d["story_forces"]["vx"] = 0
    if cambio == "caso": d["columnas"] = d["columnas"].iloc[1:]
    if cambio == "fuerza":
        d["columnas"]["V2"] = d["columnas"]["V2"].astype(object)
        d["columnas"].loc[0, "V2"] = "invalido"
    if cambio == "duplicado": d["columnas"] = pd.concat([d["columnas"], d["columnas"].iloc[:1]])
    if cambio == "equilibrio": d["fuerzas_muros"].loc[0, "F1"] = -50
    if cambio == "modal": d["columnas"]["CaseType"] = "LinRespSpec"
    r = clasificar_datos_sistema(d)
    assert r["direcciones"]["x"]["estado"] == "pendiente"
    assert r["sistema_x"] is None
    assert "pendiente" in paso15_sistema(r, "X")


@pytest.mark.parametrize("p,sistema", [(0, "portico"), (20, "portico"), (20.01, "dual"), (69.99, "dual"),
                                      (70, "muros_estructurales"), (100, "muros_estructurales")])
def test_limites(p, sistema):
    assert clasificar_porcentaje(p) == sistema


def test_albanileria_no_se_clasifica_como_muro_de_concreto():
    d = datos_simples(); d["muros"]["W"]["material"] = "albanileria"
    r = clasificar_datos_sistema(d)
    assert r["sistema_y"] == "albanileria"
    assert verificar_r0(r, "y", 3, "albanileria")["estado"] == "compatible"
    assert verificar_r0(r, "y", 6, "concreto_armado")["estado"] == "incompatible"


def test_material_sin_identificar_impide_cierre():
    d = datos_simples(); d["muros"]["W"]["material"] = "desconocido"
    r = clasificar_datos_sistema(d)
    assert r["direcciones"]["y"]["estado"] == "pendiente"
    assert verificar_r0(r, "y", 3, "albanileria")["estado"] == "pendiente"


def test_r0_mayor_no_se_acepta_y_emdl_no_se_deduce_del_reparto():
    r = clasificar_datos_sistema(datos_simples())
    assert verificar_r0(r, "x", 8, "concreto_armado")["estado"] == "incompatible"
    assert verificar_r0(r, "x", 7, "concreto_armado")["estado"] == "compatible"
    assert verificar_r0(r, "y", 3.5, "emdl")["estado"] == "pendiente"


def test_porcentajes_invariantes_a_escala_de_unidades():
    a = [{"tipo": "columna", "material": "concreto_armado", "fx": -38},
         {"tipo": "muro", "material": "concreto_armado", "fx": -62}]
    b = copy.deepcopy(a)
    for fila in b: fila["fx"] *= 2204.62262185
    assert evaluar_reparto(a, -100, "x")["pct_muros"] == pytest.approx(
        evaluar_reparto(b, -220462.262185, "x")["pct_muros"])


def test_no_acepta_basal_de_otro_caso():
    assert clasificar_datos_sistema(datos_simples(), {"x": 80})["direcciones"]["x"]["estado"] == "pendiente"
