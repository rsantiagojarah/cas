"""Regresiones numéricas y cobertura con geometrías de capacidad conocidas."""
import math
import pytest
from axis.columnas.delta import _calc_delta, _calc_pc, compute_delta
from axis.columnas.forces import compute_final_forces
from axis.columnas.verification import compute_pm_verification, compute_pm_summary
from axis.columnas.axes import global_directions, vertical_frame
from axis.cli.columnas_properties_values import parse_values
from axis.core.exceptions import InvalidInput


def points():
    return [dict(angle=a, p=p, m2=m2*f, m3=m3*f)
            for a, m2, m3 in ((0, 0, 10), (90, 2, 0), (180, 0, -3), (270, -4, 0))
            for p, f in ((-100, 0), (0, 1), (100, 0))]


def assignment(**extra):
    return dict(Unique_Name="C1", Diagrama_Nominal="S", Diagrama_Ultimo="S",
                EjesConfirmados=True, Giro=0, Origen2=0, Origen3=0, **extra)


def force(**extra):
    row = dict(Story="S1", Unique_Name="C1", Station=0, Output_Case="U", Step_Type="", P=0, M2=1, M3=0)
    return dict(row, **extra)


def test_delta_uses_the_normative_denominator_and_never_resets_invalid_values_to_one():
    assert _calc_delta(1, 50000, 100000) == pytest.approx(3)
    assert _calc_delta(0.4, 0, 100000) == 1
    for pressure in (75000, 100000, 134000):
        with pytest.raises(ValueError):
            _calc_delta(1, pressure, 100000)
    with pytest.raises(ValueError):
        _calc_pc(0, 1, 300)


@pytest.mark.parametrize("arguments", [
    ["--dos-inercias", "1", "300", "5000000", "2000000", "1500", "0.5"],
    ["--k", "1", "--lu", "300", "--ix", "5000000", "--iy", "2000000", "--ag", "1500", "--bd", "0.5"],
])
def test_properties_do_not_shift_optional_materials_or_the_two_inertias(arguments):
    result = parse_values(arguments)
    assert result["Ix"] == 5000000 and result["Iy"] == 2000000
    assert result["Ag"] == 1500 and result["Bd"] == 0.5 and result["fc"] == 210


def test_ambiguous_legacy_values_require_an_explicit_mode_and_validate_numbers():
    with pytest.raises(InvalidInput, match="ambigua"):
        parse_values(["1", "300", "5000000", "2000000", "1500", "0.5"])
    assert parse_values(["--una-inercia", "1", "300", "5000000", "1500", "0.5", "280"])["fc"] == 280
    assert parse_values(["1", "300", "5000000", "1500", "0.5"])["Iy"] == 5000000
    with pytest.raises(InvalidInput):
        parse_values(["--dos-inercias", "1", "0", "nan", "2", "3", "0.5"])


def test_unknown_assignments_diagrams_and_calculation_errors_remain_visible():
    rows = [force(), force(Unique_Name="C2"), force(M2="no numérico")]
    result = compute_pm_verification(rows, [assignment()], {"S": points()}, {"S": points()})
    assert len(result) == 3 and result[0]["Cumple"] == "Si"
    assert result[1]["Cumple"] == result[2]["Cumple"] == "SV"
    summary = compute_pm_summary(result)
    assert all(row["Cumple"] == "SV" for row in summary)
    assert compute_pm_verification([force()], [assignment()], {"S": points()}, {})[0]["Cumple"] == "SV"


def test_signed_moments_and_translated_origins_use_the_assigned_reference():
    result = compute_pm_verification([force(M2=0, M3=-4)], [assignment()], {}, {"S": points()})[0]
    assert result["Cumple"] == "No" and result["M3"] == -4
    changed = assignment()
    changed.update(Giro=90, Origen2=0.1)
    result = compute_pm_verification([force(P=-10, M2=0, M3=0)], [changed], {}, {"S": points()})[0]
    assert result["M2"] == pytest.approx(-1) and result["M3"] == pytest.approx(0, abs=1e-9)


def test_incomplete_envelopes_are_pending_and_complete_ones_evaluate_signed_design_corners():
    maximum = force(Step_Type="Max", P=0, M2=1, M3=8)
    minimum = force(Step_Type="Min", P=-10, M2=-3, M3=-2)
    assert compute_pm_verification([maximum], [assignment()], {}, {"S": points()})[0]["Cumple"] == "SV"
    result = compute_pm_verification([maximum, minimum], [assignment()], {}, {"S": points()})
    assert len(result[0]["Design_Cases"]) == 8 and len(result) == 2
    assert "no simultaneidad" in result[0]["Metodo"]
    assert result[0]["Raw_M2"] == 1 and result[1]["Raw_M2"] == -3


def test_global_stability_is_mapped_to_the_actual_local_axes():
    assert global_directions(vertical_frame(0), "X") == ["X"]
    assert global_directions(vertical_frame(90), "X") == ["Y"]
    assert global_directions(vertical_frame(37), "X") == ["X", "Y"]
    with pytest.raises(ValueError):
        global_directions(None, "X")


def test_missing_magnification_never_uses_an_implicit_unit_factor():
    result = compute_final_forces([force()], [])
    assert result[0]["Estado"] == "SIN VERIFICAR"
    assert result[0]["M2"] == 1


def test_slenderness_uses_the_most_restrictive_limit_and_envelopes_use_cm_one():
    from axis.columnas.extremos import _calc_extreme_moments
    from axis.columnas.cm import _calc_cm_max
    rows = [force(Output_Case=case, Station=station, M3=moment)
            for case, values in (("SIMPLE", (10, 10)), ("DOBLE", (-10, 10)))
            for station, moment in zip((0, 3), values)]
    m1, m2, _ = _calc_extreme_moments(rows, "M3")
    assert m1 / m2 == 1
    assert _calc_cm_max([force(Step_Type="Max")], "M2")[2] == 1
