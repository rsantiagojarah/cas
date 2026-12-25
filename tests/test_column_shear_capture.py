"""Captura de cortantes y geometría mediante API simulada sin setters."""
from types import SimpleNamespace
import pandas as pd
import pytest
from axis.data.column_tables import column_forces
from axis.data.column_shear_capture import capture_shear


def test_imperial_forces_and_torsion_are_converted_and_missing_shear_is_preserved():
    frame = pd.DataFrame([dict(Story="S", UniqueName="C", Station=100, OutputCase="U", P=-1000,
                               M2=1000, M3=-2000, V2=3000, V3=-4000, T=5000)])
    row = column_forces(frame, "lb", "in")[0]
    assert row["V2"] == pytest.approx(3000*.00045359237)
    assert row["V3"] == pytest.approx(-4000*.00045359237)
    assert row["T"] == pytest.approx(5000*.00045359237*.0254)
    assert row["Station"] == pytest.approx(2.54)
    assert "V3" not in column_forces(frame.drop(columns="V3"), "lb", "in")[0]


def test_clear_height_uses_end_offsets_and_never_unbraced_length():
    sap = SimpleNamespace(RespCombo=SimpleNamespace(GetTypeCombo=lambda name: [0, 0],
                          GetCaseList=lambda name: [1, [0], ["S"], [1], 0]),
                          LoadCases=SimpleNamespace(GetTypeOAPI=lambda name: [4, 0, 0]),
                          FrameObj=SimpleNamespace(GetPoints=lambda name: ["I", "J", 0],
                          GetEndLengthOffset=lambda name: [True, .2, .4, .5, 0]),
                          PointObj=SimpleNamespace(GetCoordCartesian=lambda name: [0, 0, 0 if name == "I" else 3, 0]))
    result, cases = capture_shear(sap, ["U"], ["C1"], lambda *a, **k: pytest.fail("Sin casos estáticos"), "tf", "m")
    assert result["geometry"]["C1"]["clear_height_cm"] == pytest.approx(240)
    assert result["geometry"]["C1"]["length_cm"] == pytest.approx(300)
    assert result["cases"]["S"]["seismic"] is True
    assert cases == []


def test_invalid_offsets_remain_an_error_instead_of_using_story_height():
    sap = SimpleNamespace(RespCombo=SimpleNamespace(GetTypeCombo=lambda name: [0, 0],
                          GetCaseList=lambda name: [1, [0], ["S"], [1], 0]),
                          LoadCases=SimpleNamespace(GetTypeOAPI=lambda name: [4, 0, 0]),
                          FrameObj=SimpleNamespace(GetPoints=lambda name: ["I", "J", 0],
                          GetEndLengthOffset=lambda name: [True, 2, 2, 0, 0]),
                          PointObj=SimpleNamespace(GetCoordCartesian=lambda name: [0, 0, 0 if name == "I" else 3, 0]))
    result, _ = capture_shear(sap, ["U"], ["C1"], None, "tf", "m")
    assert "error" in result["geometry"]["C1"]
    assert "clear_height_cm" not in result["geometry"]["C1"]
