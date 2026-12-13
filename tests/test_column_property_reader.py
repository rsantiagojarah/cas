"""Propiedades nativas simuladas: conversión, ejes, materiales efectivos y datos automáticos pendientes."""
from types import SimpleNamespace as NS
import pytest

from axis.data.column_property_reader import capture_properties
from axis.data.column_property_factors import read_design_factors


def model(units="m", factors=None, material_override=""):
    scale = 1 if units == "m" else 100
    force = 1000 / 9.80665 if units == "m" else 1
    stress = force / (100 / scale) ** 2
    fields = ["Story", "UniqueName", "LMajor", "LMinor", "KMajor", "KMinor"]
    data = ["S1", "C1", *(factors or [0.9, 0.8, 1.2, 0.7])]
    section = NS(GetTypeOAPI=lambda name: (8, 0),
                 GetSectProps=lambda name: (0.12*scale**2, 0, 0, 0, 0.0016*scale**4, 0.0009*scale**4, *([0]*6), 0),
                 GetRectangle=lambda name: ("", "CONC", .3*scale, .4*scale, 0, "", "", 0),
                 GetMaterial=lambda name: ("CONC", 0), GetRebarColumn=lambda name: ("REBAR", "TIES", 0))
    material = NS(GetTypeOAPI=lambda name: (6 if name == "REBAR" else 2, 0, 0),
                  GetOConcrete_1=lambda name: ((280 if name == "OVERRIDE" else 210)/stress, False, *([0]*8), 0),
                  GetMPIsotropic=lambda name: (250000/stress, 0.2, 0, 0, 0),
                  GetORebar_1=lambda name: (4200/stress, *([0]*9), 0))
    frame = NS(GetSection=lambda name: ("R30X40", "", 0), GetMaterialOverwrite=lambda name: (material_override, 0),
               GetPoints=lambda name: ("A", "B", 0))
    return NS(PropFrame=section, PropMaterial=material, FrameObj=frame,
              PointObj=NS(GetCoordCartesian=lambda point: (0, 0, 3*scale if point == "B" else 0, 0)),
              DesignConcrete=NS(GetCode=lambda: ("ACI 318-19", 0)),
              DatabaseTables=NS(GetTableForDisplayArray=lambda *a, **k: ([], 1, fields, 1, data, 0)))


def read(sap, force="kN", length="m"):
    return capture_properties(sap, [dict(Story="S1", Unique_Name="C1")], force, length)


@pytest.mark.parametrize("force,length", [("kN", "m"), ("kgf", "cm")])
def test_native_geometry_and_materials_convert_without_modifiers_or_empirical_ec(force, length):
    rows, source = read(model(length), force, length)
    row = rows[0]
    assert row["Ag"] == pytest.approx(1200)
    assert row["Ix"] == pytest.approx(160000) and row["Iy"] == pytest.approx(90000)
    assert row["fc"] == pytest.approx(210) and row["fy"] == pytest.approx(4200)
    assert row["Ec"] == pytest.approx(250000)  # Módulo definido en el modelo; no 15000 sqrt(fc).
    assert row["k2"] == 0.7 and row["k3"] == 1.2
    assert row["lu2"] == pytest.approx(240) and row["lu3"] == pytest.approx(270)
    assert row["k"] is None and row["lu"] is None
    assert row["Estado"] == "SIN VERIFICAR" and "Bd" in row["Motivo"]
    assert source["S1"]["C1"]["factors"]["raw"]["LMajor".lower()] == 0.9


def test_material_overwrite_is_the_effective_concrete_and_rebar_remains_separate():
    rows, source = read(model(material_override="OVERRIDE"))
    assert rows[0]["fc"] == pytest.approx(280) and rows[0]["fy"] == pytest.approx(4200)
    assert source["S1"]["C1"]["concrete"] == "OVERRIDE"
    assert source["S1"]["C1"]["rebar"] == "REBAR"


@pytest.mark.parametrize("force,length,scale", [("kN", "m", 1), ("kgf", "cm", 100)])
def test_minimum_moment_depths_use_native_rectangle_dimensions_and_units(force, length, scale):
    sap = model(length)
    sap.PropFrame.GetRectangle = lambda name: ("", "CONC", .3*scale, .4*scale, 0, "", "", 0)
    rows, _ = read(sap, force, length)
    assert rows[0]["h2"] == pytest.approx(30) and rows[0]["h3"] == pytest.approx(40)
    assert "GetRectangle" in rows[0]["Depth_Source"]


def test_zero_automatic_values_are_pending_without_assuming_k_one_or_story_height():
    rows, sources = read(model(factors=[0, 0, 0, 0]))
    assert all(rows[0][name] is None for name in ("k2", "k3", "lu2", "lu3"))
    assert rows[0]["Estado"] == "SIN VERIFICAR"
    assert "Automático" in sources["S1"]["C1"]["issues"][0]


def test_duplicate_native_factor_rows_are_not_silently_selected():
    sap = model()
    original = sap.DatabaseTables.GetTableForDisplayArray
    result = list(original())
    result[3], result[4] = 2, result[4]*2
    sap.DatabaseTables.GetTableForDisplayArray = lambda *a, **k: result
    rows, sources = read(sap)
    assert rows[0]["k2"] is None and rows[0]["lu3"] is None
    assert sources["S1"]["C1"]["issues"]


def test_missing_end_coordinates_does_not_turn_the_object_or_floor_height_into_lu():
    sap = model()
    sap.PointObj.GetCoordCartesian = lambda name: (0, 0, 0, 1)
    rows, _ = read(sap)
    assert rows[0]["k2"] == 0.7 and rows[0]["k3"] == 1.2
    assert rows[0]["lu2"] is None and rows[0]["lu3"] is None


def test_a_failed_rebar_query_preserves_geometry_but_never_invents_fy():
    sap = model()
    sap.PropFrame.GetRebarColumn = lambda name: ("", "", 1)
    rows, source = read(sap)
    assert rows[0]["fy"] is None and rows[0]["Ag"] == pytest.approx(1200)
    assert any("Acero longitudinal" in issue for issue in source["S1"]["C1"]["issues"])


def test_nonprismatic_sections_are_not_replaced_by_one_section_or_stale_properties():
    sap = model()
    sap.PropFrame.GetTypeOAPI = lambda name: (14, 0)
    rows, _ = read(sap)
    assert rows[0]["Ag"] is None and rows[0]["fc"] is None


def test_api_errors_and_incomplete_factor_tables_are_explicit():
    sap = model()
    sap.DatabaseTables.GetTableForDisplayArray = lambda *a, **k: ([], 1, [], 0, [], 1)
    context = read_design_factors(sap)
    assert context["error"] and not context["records"]
    rows, _ = read(sap)
    assert rows[0]["k2"] is None and rows[0]["Ag"] == pytest.approx(1200)


def test_reads_once_per_type_and_material_in_a_batch_without_loading_com():
    sap = model()
    original, calls = sap.PropFrame.GetSectProps, []

    def geometry(name):
        calls.append(name)
        return original(name)

    sap.PropFrame.GetSectProps = geometry
    rows, _ = capture_properties(sap, [dict(Story="S1", Unique_Name=name) for name in ("C1", "C2")], "kN", "m")
    assert len(rows) == 2 and calls == ["R30X40"]
