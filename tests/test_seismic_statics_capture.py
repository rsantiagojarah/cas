"""Captura y ejes con API simulada; resultados ausentes nunca se sustituyen por datos inventados."""

import pandas as pd
import pytest

from axis.data.seismic_capture import capture_seismic, story_shears
from seismic_fakes import FakeSap


@pytest.mark.parametrize("unit", [12, 1, 6, 14])
def test_native_units_model_identity_and_display_contract_are_preserved(tmp_path, unit):
    sap = FakeSap(tmp_path, unit)
    data, returned = capture_seismic(sap=sap, reader=sap.reader)
    assert returned is sap and sap.unit == unit and sap.locked and sap.events == []
    assert data["model"]["path"] == str(sap.path.resolve()).casefold()
    assert data["shears"]["X"]["Piso bajo"] == pytest.approx(100)
    assert data["static_base"]["X"] == pytest.approx(150)
    assert data["stories"]["Techo"]["elevation_m"] == pytest.approx(12)
    assert data["diaphragms"]["Techo"]["width_y_m"] == pytest.approx(8)
    assert data["selection"]["restored"]


@pytest.mark.parametrize("kind", ["empty", "unlocked", "unfinished", "eccentric", "combined", "rotated"])
def test_nonrepresentative_input_is_rejected_before_any_mutation(tmp_path, kind):
    sap = FakeSap(tmp_path)
    if kind == "empty":
        sap.coords.clear()
    elif kind == "unlocked":
        sap.locked = False
    elif kind == "unfinished":
        sap.statuses["SPX"] = 1
    elif kind == "eccentric":
        sap.eccentricity = .05
    elif kind == "combined":
        sap.component_override["SPX"] = [("U1", "ME", 9.8, "Global", 0), ("U2", "ME", 2.94, "Global", 0)]
    elif kind == "rotated":
        sap.component_override["SPX"] = [("U1", "ME", 9.8, "Global", 90)]
    with pytest.raises(ValueError):
        capture_seismic(sap=sap, reader=sap.reader)
    assert sap.events == []


def test_multiple_diaphragms_are_not_arbitrarily_split(tmp_path):
    sap = FakeSap(tmp_path)

    def reader(*args, **kwargs):
        frame, meta = sap.reader(*args, **kwargs)
        if args[1] == "Centers Of Mass And Rigidity":
            frame = pd.concat([frame, frame.iloc[:1]], ignore_index=True)
        return frame, meta

    with pytest.raises(ValueError, match="único diafragma"):
        capture_seismic(sap=sap, reader=reader)
    assert sap.events == []


def test_max_min_envelopes_are_used_as_magnitudes_without_pairing_components():
    rows = [dict(Story="S", OutputCase="SPX", Location="Bottom", StepType=step, VX=value)
            for step, value in (("Max", 100), ("Min", -110))]
    assert story_shears(pd.DataFrame(rows), {"S": {}}, "SPX", "X", 1, spectral=True) == {"S": 110}
    with pytest.raises(ValueError, match="ambiguos"):
        story_shears(pd.DataFrame(rows + rows[:1]), {"S": {}}, "SPX", "X", 1, spectral=True)


def test_missing_shear_is_not_a_zero_or_a_pass(tmp_path):
    sap = FakeSap(tmp_path)

    def reader(*args, **kwargs):
        frame, meta = sap.reader(*args, **kwargs)
        if args[1] == "Story Forces":
            frame = frame[~((frame.Story == "Techo") & (frame.OutputCase == "SPY"))]
        return frame, meta

    with pytest.raises(ValueError, match="ausentes"):
        capture_seismic(sap=sap, reader=reader)


def test_context_change_during_capture_is_detected(tmp_path):
    sap = FakeSap(tmp_path)

    def reader(*args, **kwargs):
        result = sap.reader(*args, **kwargs)
        if args[1] == "Centers Of Mass And Rigidity":
            sap.unit = 6
        return result

    with pytest.raises(ValueError, match="cambiaron"):
        capture_seismic(sap=sap, reader=reader)
