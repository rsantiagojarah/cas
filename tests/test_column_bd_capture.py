"""Lectura de definiciones CSI y esfuerzos estáticos usando exclusivamente dobles de ETABS."""
from types import SimpleNamespace as NS
import pandas as pd
import pytest
from axis.data.column_bd_capture import capture_bd, read_case


def model():
    combos = {"G": [(0, "D", 1.4), (0, "L", 1.7), (0, "SX", 1)]}
    loads = {"D": [("Load", "PP", 1)], "L": [("Load", "CV", 1)]}

    def arrays(values):
        return (len(values), *[list(column) for column in zip(*values)], 0)

    return NS(
        RespCombo=NS(GetTypeCombo=lambda name: (0, 0), GetCaseList=lambda name: arrays(combos[name])),
        LoadCases=NS(GetTypeOAPI=lambda name: (4 if name == "SX" else 1, 0, 0),
                     StaticLinear=NS(GetInitialCase=lambda name: ("", 0), GetLoads=lambda name: arrays(loads[name]))),
        LoadPatterns=NS(GetLoadType=lambda name: (dict(PP=1, CV=3)[name], 0)), combos=combos, loads=loads)


def reader(calls):
    def capture(sap, table, combinations=None, cases=None):
        calls.append((table, combinations, cases))
        return pd.DataFrame([dict(Story="S1", UniqueName="C1", Station=0, OutputCase=name, P=-60 if name == "D" else -20,
                                  M2=0, M3=0) for name in cases]), {"restored": True}
    return capture


def test_captures_coefficients_types_criterion_and_case_forces_in_one_additional_read():
    calls = []
    data, forces = capture_bd(model(), ["G"], {"live_fraction": 0.25}, reader(calls), "tf", "m")
    assert calls == [("Element Forces - Columns", [], ["D", "L"])]
    assert data["cases"]["D"]["fraction"] == 1 and data["cases"]["L"]["fraction"] == 0.25
    assert data["cases"]["SX"]["fraction"] == 0 and data["selection"]["restored"]
    assert data["combinations"]["G"]["members"][1]["factor"] == 1.7
    assert forces[0]["P"] == -60


def test_missing_live_fraction_is_pending_instead_of_a_zero_or_sixty_percent_default():
    data, _ = capture_bd(model(), ["G"], {}, reader([]), "tf", "m")
    assert data["cases"]["L"]["fraction"] is None
    assert "--fraccion-viva" in data["cases"]["L"]["error"]
    assert data["cases"]["D"]["fraction"] == 1


def test_internal_case_load_factors_are_recorded_but_not_applied_to_case_forces_twice():
    sap = model()
    sap.loads["D"] = [("Load", "PP", 2)]
    data, forces = capture_bd(sap, ["G"], {"live_fraction": 0}, reader([]), "tf", "m")
    assert data["cases"]["D"]["loads"][0]["factor"] == 2
    assert forces[0]["P"] == -60


def test_mixed_duration_case_requires_an_explicit_criterion_or_separate_cases():
    sap = model()
    sap.loads["D"] = [("Load", "PP", 1), ("Load", "CV", 1)]
    policy = {"live_fraction": 0.25, "case_fractions": {}}
    assert "distinta duración" in read_case(sap, "D", policy)["error"]
    policy["case_fractions"]["D"] = 0.8
    captured = read_case(sap, "D", policy)
    assert captured["fraction"] == 0.8 and "error" not in captured


def test_unknown_pattern_names_do_not_control_the_classification():
    sap = model()
    sap.loads["D"] = [("Load", "anything", 1)]
    sap.LoadPatterns.GetLoadType = lambda name: (2, 0)
    result = read_case(sap, "D", {"live_fraction": None, "case_fractions": {}})
    assert result["fraction"] == 1
    sap.LoadPatterns.GetLoadType = lambda name: (8, 0)
    assert "error" in read_case(sap, "D", {"live_fraction": None, "case_fractions": {}})


def test_initial_conditions_and_unsupported_case_types_are_not_assumed_zero():
    sap = model()
    sap.LoadCases.StaticLinear.GetInitialCase = lambda name: ("PDELTA", 0)
    assert "condición inicial" in read_case(sap, "D", {"live_fraction": 0, "case_fractions": {}})["error"]
    sap.LoadCases.GetTypeOAPI = lambda name: (2, 0, 0)
    assert "error" in read_case(sap, "D", {"live_fraction": 0, "case_fractions": {}})


def test_failure_reading_the_case_table_aborts_capture_instead_of_creating_an_empty_success():
    def failure(*args, **kwargs):
        raise ValueError("No se restauró selección")

    with pytest.raises(ValueError, match="selección"):
        capture_bd(model(), ["G"], {"live_fraction": 0.25}, failure, "tf", "m")


def test_invalid_fraction_is_rejected_before_any_read():
    with pytest.raises(ValueError):
        capture_bd(NS(), ["G"], {"live_fraction": 25}, reader([]), "tf", "m")


def test_extra_case_capture_remains_inside_the_original_model_state_and_unit_checks():
    from axis.columnas.axes import vertical_frame
    from axis.data.column_capture import capture_columns

    sap, calls = model(), []
    sap.GetPresentUnits, sap.GetModelFilename, sap.GetModelIsLocked = lambda: 12, lambda: "simulado.EDB", lambda: True
    sap.RespCombo.GetNameList = lambda: (1, ["G"], 0)
    sap.FrameObj = NS(GetTransformationMatrix=lambda name: (vertical_frame(0)["matrix"], 0))
    sap.Story = NS(GetStories=lambda: (1, ["S1"], [3], [3], False, [0], [0], [0], 0))

    def capture(sap, table, combinations=None, cases=None):
        if cases == ["D", "L"]:
            return reader(calls)(sap, table, combinations, cases)
        if table == "Element Forces - Columns":
            rows = [dict(Story="S1", UniqueName="C1", Station=0, OutputCase="G", P=-118, M2=1, M3=1)]
        elif table == "Story Forces":
            rows = [dict(Story="S1", OutputCase="G", Location="Bottom", P=100, VX=50, VY=50)]
        else:
            rows = [dict(Story="S1", OutputCase=case, Direction=direction, Drift=0.001)
                    for case, direction in (("SPX", "X"), ("SPY", "Y"))]
        return pd.DataFrame(rows), {"restored": True}

    captured = capture_columns(sap=sap, reader=capture, bd_policy={"live_fraction": 0.25})
    assert captured["bd"]["policy"]["live_fraction"] == 0.25
    assert len(captured["tables"]["col_casos_bd"]) == 2 and captured["metadata"]["csi_units"] == 12
    assert calls == [("Element Forces - Columns", [], ["D", "L"])]
