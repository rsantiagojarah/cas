"""Lectura simulada de ETABS: unidades, ejes, tablas completas y ausencia de escrituras."""
from types import SimpleNamespace
import pandas as pd
import pytest

from axis.columnas.axes import vertical_frame
from axis.data.column_capture import capture_columns
from axis.data.column_tables import column_forces


def model(units=6):
    return SimpleNamespace(
        GetPresentUnits=lambda: units, GetModelIsLocked=lambda: True, GetModelFilename=lambda: "simulado.EDB",
        RespCombo=SimpleNamespace(GetNameList=lambda: (1, ["G"], 0)),
        FrameObj=SimpleNamespace(GetTransformationMatrix=lambda un: (vertical_frame(90)["matrix"], 0)),
        Story=SimpleNamespace(GetStories=lambda: (1, ["S1"], [3], [3], False, [0], [0], [0], 0)),
    )


def reader(sap, table, combinations=None, cases=None):
    if table == "Element Forces - Columns":
        result = pd.DataFrame([dict(Story="S1", UniqueName="C1", Station=3, OutputCase="G", P=-98.0665, M2=0, M3=98.0665)])
    elif table == "Story Forces":
        result = pd.DataFrame([dict(Story="S1", OutputCase="G", Location="Bottom", P=98.0665, VX=98.0665, VY=0)])
    else:
        assert cases == ["SPX", "SPY"]
        result = pd.DataFrame([dict(Story="S1", OutputCase="SPX", Direction="X", Drift=0.001),
                               dict(Story="S1", OutputCase="SPY", Direction="Y", Drift=0.002)])
    return result, {"restored": True}


def test_capture_keeps_model_units_and_reads_native_axes_without_any_set_or_save_methods():
    result = capture_columns(sap=model(), reader=reader)
    row = result["tables"]["col_esfuerzos"][0]
    assert row["P"] == pytest.approx(-10) and row["M3"] == pytest.approx(10)
    assert row["Station"] == 3
    assert result["tables"]["col_alturas"] == [{"Story": "S1", "Height": 3}]
    assert result["frames"]["C1"]["matrix"] == vertical_frame(90)["matrix"]
    assert result["metadata"]["csi_units"] == 6


def test_missing_moment_components_are_rejected_instead_of_filled_with_zero():
    frame = pd.DataFrame([dict(Story="S1", UniqueName="C1", Station=0, OutputCase="G", P=-10, M3=5)])
    with pytest.raises(ValueError, match="M2"):
        column_forces(frame)


def test_nonfinite_or_invalid_numeric_components_are_not_silently_coerced():
    frame = pd.DataFrame([dict(Story="S1", UniqueName="C1", Station=0, OutputCase="G", P=-10, M2="x", M3=5)])
    with pytest.raises(ValueError):
        column_forces(frame)
    frame["M2"] = float("nan")
    with pytest.raises(ValueError):
        column_forces(frame)


def test_unknown_reference_is_kept_as_a_pending_reason_without_inventing_rotation():
    sap = model()
    sap.FrameObj.GetTransformationMatrix = lambda un: ([], 1)
    result = capture_columns(sap=sap, reader=reader)
    assert "error" in result["frames"]["C1"] and "matrix" not in result["frames"]["C1"]


def test_capture_fails_if_model_is_swapped_or_unlocked_during_read():
    sap = model()
    values = iter([True, False])
    sap.GetModelIsLocked = lambda: next(values)
    with pytest.raises(ValueError, match="estado del modelo"):
        capture_columns(sap=sap, reader=reader)


def test_an_explicit_unknown_combination_fails_before_table_reads():
    with pytest.raises(ValueError, match="existentes"):
        capture_columns(["NO_EXISTE"], sap=model(), reader=lambda *a, **k: pytest.fail("No debe leer tablas"))
