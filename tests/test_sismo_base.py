"""Base unica con desniveles y corte opcional sobre sotanos. Sin conexion real."""
from unittest.mock import Mock

import pandas as pd
import pytest

from axis.cli.sismo_handlers_2026 import handle_sismo_2026
from axis.core.exceptions import InvalidInput
from axis.data.etabs_base import nivel_base
from axis.data.etabs_sistema import leer_datos_sistema
from axis.sismico.sistema_clasificacion import evaluar_reparto
from axis.sismico.sistema_estructural import clasificar_datos_sistema


@pytest.fixture
def modelo(monkeypatch):
    sap = Mock()
    sap.Story.GetStories.return_value = (3, ["Base", "P1", "P2", "M1"], [-3, 0, 3, 4.5], [0, 3, 3, 4.5], [], [], [], [], 0)
    sap.GetPresentUnits.return_value = 9
    sap.SetPresentUnits.return_value = 0
    sap.DatabaseTables.GetAllTables.return_value = (2, ["Wall Object Connectivity", "Frame Assignments - Material Overwrites"],
                                                   [], [], [True, True], 0)
    sap.FrameObj.GetSection.return_value = ("C", "", 0)
    sap.PropFrame.GetMaterial.return_value = ("FC", 0)
    sap.PropMaterial.GetTypeOAPI.return_value = (2, 0)
    sap.FrameObj.GetTransformationMatrix.return_value = ([0, 1, 0, 0, 0, 1, 1, 0, 0], 0)
    puntos = pd.DataFrame([dict(UniqueName=str(i), X=0, Y=0, Z=z) for i, z in enumerate([-3, 0, 3, 4.5])])
    barras = pd.DataFrame([dict(UniqueName=n, Story=s, UniquePtI=i, UniquePtJ=j)
                           for n, s, i, j in [("S", "P1", 0, 1), ("A", "P2", 1, 2), ("B", "M1", 0, 3)]])
    columnas = pd.DataFrame([dict(UniqueName=n, OutputCase=c, CaseType="LinStatic", Station=z, P=0, V2=v, V3=v)
                             for n, z, v in [("S", 0, 70), ("A", 0, 50), ("B", 0, 30), ("B", 3, 10)]
                             for c in ("SISMOX", "SISMOY")])
    casos = [dict(OutputCase=c, CaseType="LinStatic") for c in ("SISMOX", "SISMOY")]
    tablas = {"Point Object Connectivity": puntos, "Column Object Connectivity": barras, "Element Forces - Columns": columnas,
              "Base Reactions": pd.DataFrame([dict(r, FX=-100, FY=-100) for r in casos]),
              "Story Forces": pd.DataFrame([dict(r, Story="P2", Location="Bottom", VX=-60, VY=-60) for r in casos])}
    for mod in ("etabs_base", "etabs_sistema"):
        monkeypatch.setattr("axis.data." + mod + ".get_table", lambda key, **kwargs: tablas[key])
    monkeypatch.setattr("axis.data.etabs_sistema.conectar_con_etabs", lambda **kwargs: (sap, None, None))
    return sap


@pytest.mark.parametrize("base,nombres,z,total", [(None, {"S", "B"}, -3, 100), ("p1", {"A", "B"}, 0, 60)])
def test_corte_por_cota(modelo, base, nombres, z, total):
    datos = leer_datos_sistema(base)
    assert set(datos["barras"]) == nombres and datos["cota"] == z
    r = clasificar_datos_sistema(datos)
    assert r["cortante_basal_x"] == total and r["sistema_y"] == "portico"
    modelo.SetPresentUnits.assert_called_with(9)


@pytest.mark.parametrize("nivel", ["M1", "Falso"])
def test_base_invalida(modelo, nivel):
    with pytest.raises(InvalidInput):
        nivel_base(modelo, nivel)


def test_muros_transversales():
    elementos = [dict(tipo="muro", fx=-85, material="concreto_armado", eje="x"),
                 dict(tipo="muro", fx=-1, material="albanileria", eje="y"),
                 dict(tipo="columna", fx=-14, material="concreto_armado")]
    r = evaluar_reparto(elementos, -100, "x")
    assert r["sistema"] == "muros_estructurales" and r["pct_plano"] == 85 and r["error_equilibrio"] == 0
    elementos[1]["eje"] = "x"
    assert evaluar_reparto(elementos, -100, "x")["estado"] == "pendiente"


@pytest.mark.parametrize("sufijo", ["--base", "--base P1 --base P2"])
def test_opcion_incompleta(sufijo):
    with pytest.raises(InvalidInput, match="--base"):
        handle_sismo_2026(("X 4 C S3 6 1 1 concreto " + sufijo).split())


@pytest.mark.parametrize("comando", ["X 4 C S3 6 1 1 concreto", "rapido X 4 C S3 6 concreto - -"])
def test_opcion_base_llega_a_fuente(monkeypatch, tmp_path, comando):
    from axis.cli import sismo_handlers_2026 as cli

    fuente = Mock()
    monkeypatch.setattr(cli, "EtabsSource", fuente)
    monkeypatch.setattr(cli, "_get_project_path", lambda: tmp_path)
    monkeypatch.setattr(cli, "ejecutar_analisis_sismico", lambda *a, **kw: {"cl": {"nivel_base": "P1"}})
    monkeypatch.setattr(cli, "_construir_salida_pasos", lambda *a: (["resultado"], []))
    guardar = Mock(return_value="")
    monkeypatch.setattr(cli, "_registrar_analisis_2026", guardar)
    handle_sismo_2026((comando + " --base P1").split())
    fuente.assert_called_once_with(base="P1")
    assert guardar.call_args.args[1]["base"] == "P1"
