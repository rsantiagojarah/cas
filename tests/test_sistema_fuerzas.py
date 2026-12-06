"""Invariancia fisica ante cambios de ejes y extremos; cobertura del corte."""
import numpy as np
import pandas as pd
import pytest

from axis.sismico.sistema_fuerzas import fuerzas_columnas, fuerzas_muros, transformar_fuerza


def matriz_vertical(angulo=0, signo=1):
    a = np.deg2rad(angulo)
    uno = np.array([0., 0., signo])
    dos = np.array([np.cos(a), np.sin(a), 0.])
    return np.column_stack([uno, dos, np.cross(uno, dos)])


@pytest.mark.parametrize("angulo", [0, 90, 180, 37])
@pytest.mark.parametrize("invertido", [False, True])
def test_misma_fuerza_global_con_ejes_y_extremos_distintos(angulo, invertido):
    t = matriz_vertical(angulo, -1 if invertido else 1)
    accion = np.array([-40., -5., -2.])
    local = t.T @ (accion if invertido else -accion)
    barra = {"i": [0, 0, 3] if invertido else [0, 0, 0],
             "j": [0, 0, 0] if invertido else [0, 0, 3], "matrix": t.reshape(-1), "material": "concreto_armado"}
    df = pd.DataFrame([{"UniqueName": "A", "OutputCase": "SISMOX", "CaseType": "LinStatic",
                        "Station": "3.0" if invertido else "0.0", "P": local[0], "V2": local[1], "V3": local[2]}])
    r = fuerzas_columnas(df, {"A": barra}, "SISMOX", 0, 1e-6)[0]
    assert r["fx"] == pytest.approx(-40)
    assert r["fy"] == pytest.approx(-5)


def test_inclinacion_incluye_componente_horizontal_de_axial():
    a = np.deg2rad(30)
    t = np.array([[np.sin(a), 0, -np.cos(a)], [0, 1, 0], [np.cos(a), 0, np.sin(a)]])
    np.testing.assert_allclose(transformar_fuerza(t, [100, 0, 0]), [50, 0, 100*np.cos(a)])


@pytest.mark.parametrize("matriz,fuerza", [(np.zeros((3, 3)), [1, 2, 3]), (np.eye(3), [1, np.nan, 3])])
def test_transformacion_invalida_no_se_acepta(matriz, fuerza):
    with pytest.raises(ValueError):
        transformar_fuerza(matriz, fuerza)


def test_muros_transforman_ejes_del_nudo_y_no_suman_otras_estaciones():
    t = matriz_vertical(90)
    f = t.T @ [-20., -10., 0.]
    nodos = {"1": {"z": 0, "matrix": t}, "2": {"z": 3, "matrix": np.eye(3)}}
    base = {"UniqueName": "W", "ShellElm": "E", "OutputCase": "SISMOX", "CaseType": "LinStatic"}
    df = pd.DataFrame([{**base, "Joint": "1", "F1": f[0], "F2": f[1], "F3": f[2]},
                       {**base, "Joint": "2", "F1": 999, "F2": 999, "F3": 999}])
    args = ({"W": {"material": "albanileria"}}, nodos, "SISMOX", 0, 1e-6)
    resultado = fuerzas_muros(df, *args)[0]
    assert resultado["fx"] == pytest.approx(-20)
    assert resultado["fy"] == pytest.approx(-10)
    with pytest.raises(ValueError, match="duplicado"):
        fuerzas_muros(pd.concat([df, df.iloc[:1]]), *args)
