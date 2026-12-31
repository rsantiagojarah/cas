"""Cortes fisicos y separacion de resultados preliminares y capacidades."""
from unittest.mock import Mock

import pytest

from axis.cli.handlers_irregular_2026 import handle_irregular_2026
from axis.data.etabs_areas_verticales import extraer_verticales
from axis.sismico.irregular_areas import ElementoVertical, comparar_areas
from axis.sismico.irregularidades_persistencia import STORE_2026, listar_analisis


def elemento(z, h, area, eje="XY", mat="A"):
    return ElementoVertical("1", "Columna" if eje == "XY" else "Muro", mat, "s", eje, z, h, area)


@pytest.mark.parametrize("a,indicador", [(0.64, "Posible extrema"), (0.65, "Posible piso debil"), (0.8, "Sin indicio por area")])
def test_umbrales(a, indicador):
    filas, _ = comparar_areas([elemento(0, 3, a), elemento(3, 6, 1)], "X")
    assert filas[0]["estado"] == indicador


def test_cortes():
    e = [elemento(0, 6, 0.36), elemento(0, 4, 1, "Y"), elemento(4, 6, 2, "Y", "B")]
    x, avisos = comparar_areas(e, "X")
    assert x[0]["ratio"] == 1 and len(x) == 1 and avisos
    y, _ = comparar_areas(e, "Y")
    assert [r["ratio"] for r in y] == [1, None, 0]


def test_adaptador_mm():
    sap = Mock()
    sap.GetPresentUnits_2.return_value = (3, 4, 2, 0)
    sap.FrameObj.GetNameList.return_value = (1, ["C"], 0)
    sap.FrameObj.GetDesignOrientation.return_value = (1, 0)
    sap.FrameObj.GetSection.return_value = ("L", "", 0)
    sap.FrameObj.GetMaterialOverwrite.return_value = ("None", 0)
    sap.FrameObj.GetPoints.return_value = ("a", "b", 0)
    sap.PropFrame.GetSectProps.return_value = (360000, 0)
    sap.PropFrame.GetMaterial.return_value = ("C", 0)
    sap.PointObj.GetCoordCartesian.side_effect = [(0, 0, 0, 0), (0, 0, 3000, 0), (2000, 0, 3000, 0), (2000, 0, 0, 0)]
    sap.AreaObj.GetNameList.return_value = (1, ["M"], 0)
    sap.AreaObj.GetDesignOrientation.return_value = (1, 0)
    sap.AreaObj.GetOpening.return_value = (False, 0)
    sap.AreaObj.GetProperty.return_value = ("P", 0)
    sap.AreaObj.GetPoints.return_value = (4, ["a", "b", "c", "d"], 0)
    sap.PropArea.GetWall.return_value = (1, 1, "C", 250, 0)
    sap.AreaObj.GetMaterialOverwrite.return_value = ("A", 0)
    _, (c, m), _ = extraer_verticales(sap)
    assert (c.area, c.superior, m.area, m.eje, m.material) == (0.36, 3, 0.5, "X", "A")
    sap.SetPresentUnits.assert_not_called()


def test_cli_resistencia(tmp_path, monkeypatch):
    for modulo in ("irregular_rigidity", "irregular_report", "irregular_records"):
        monkeypatch.setattr(f"axis.cli.{modulo}._get_project_path", lambda: tmp_path)
    datos = [elemento(0, 3, 1), elemento(3, 6, 1)]
    monkeypatch.setattr("axis.cli.irregular_areas.leer_areas_verticales", lambda: ("modelo", datos, []))
    monkeypatch.setattr("axis.reportes.docx_sismo.generar_docx_sismo", lambda *args: False)
    run = handle_irregular_2026
    assert "Ia pendiente" in run(["resistencia", "X", "etabs"])
    assert "Ia pendiente" in run(["show"])
    assert "Pendiente" in run(["report"])
    item = listar_analisis(tmp_path, store_name=STORE_2026)[0]
    assert item["factor"] is None
    run(["edit", item["id"], "resistencia", "X", "75", "100"])
    assert listar_analisis(tmp_path, store_name=STORE_2026)[0]["factor"] == 0.75
