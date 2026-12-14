"""Flujo numérico transversal, estados y cobertura de columnas simuladas."""
from copy import deepcopy
import pytest
from axis.columnas.shear import compute_column_shear, combined_summary
from axis.columnas.shear_config import validate_shear_config
from axis.columnas.axes import vertical_frame
from column_shear_cases import inputs, settings


def test_design_proposes_one_common_spacing_for_both_directions_and_does_not_mutate_inputs():
    source = inputs()
    original = deepcopy(source)
    rows, summary = compute_column_shear(source)
    assert summary[0]["Estado"] == "CUMPLE"
    assert len(rows) == 4
    for zone in ("End", "Mid"):
        selected = [row for row in rows if row["Zone"] == zone]
        assert selected[0]["Spacing_cm"] == selected[1]["Spacing_cm"]
    assert all(all(row["Checks"].values()) for row in rows)
    assert rows[0]["Vu_Design"] >= rows[0]["Vu_Analysis"]
    assert source == original


def test_verification_rejects_large_spacing_even_if_the_force_ratio_is_below_one():
    source = inputs()
    source["shear"]["columns"] = [settings(mode="verify", s_end_cm=20, s_mid_cm=20, lo_cm=50, anchorage_confirmed=True)]
    rows, summary = compute_column_shear(source)
    assert summary[0]["Estado"] == "NO CUMPLE"
    assert any(row.get("Checks", {}).get("Separacion") is False for row in rows)


@pytest.mark.parametrize("field", ["V2", "V3", "P", "T"])
def test_missing_forces_are_not_filled_with_zero_or_approved(field):
    source = inputs()
    del source["col_esfuerzos"][0][field]
    rows, summary = compute_column_shear(source)
    assert summary[0]["Estado"] == "SIN VERIFICAR"
    assert any(field in row["Motivo"] for row in rows)


def test_significant_torsion_prevents_approval_of_independent_shear_design():
    source = inputs()
    source["col_esfuerzos"][0]["T"] = 100
    rows, summary = compute_column_shear(source)
    assert summary[0]["Estado"] == "SIN VERIFICAR"
    assert all("torsión" in row["Motivo"].lower() for row in rows)


def test_partial_scope_never_approves_a_complete_column():
    rows, summary = compute_column_shear(inputs(), scope="station0")
    assert summary[0]["Estado"] == "SIN VERIFICAR"
    assert all("parcial" in row["Motivo"] for row in rows)


def test_geometry_and_effective_depths_are_not_invented():
    source = inputs()
    source["col_props"][0]["Ag"] = 800
    rows, summary = compute_column_shear(source)
    assert summary[0]["Estado"] == "SIN VERIFICAR"
    assert "Ag" in rows[0]["Motivo"]
    source = inputs()
    del source["shear"]["columns"][0]["d2_cm"]
    with pytest.raises(ValueError, match="d2"):
        compute_column_shear(source)


def test_missing_configuration_for_a_column_keeps_that_column_in_the_summary():
    source = inputs()
    source["col_props"].append(dict(source["col_props"][0], Unique_Name="C2"))
    rows, summary = compute_column_shear(source)
    assert len(summary) == 2
    assert next(row for row in summary if row["Unique_Name"] == "C2")["Estado"] == "SIN VERIFICAR"


def test_combined_result_cannot_approve_pm_pass_with_shear_failure_or_missing_data():
    pm = [dict(Story="S1", Unique_Name="C1", Ratio_Max=.1, Estado="CUMPLE")]
    for shear_state in ("NO CUMPLE", "SIN VERIFICAR"):
        summary = [dict(Story="S1", Unique_Name="C1", Ratio_Max=.2, Estado=shear_state)]
        assert combined_summary(pm, summary)[0]["Estado"] == shear_state


def test_different_global_systems_are_resolved_using_the_native_frame():
    source = inputs()
    source["axes"]["C1"] = vertical_frame(90)
    source["shear"]["systems"] = dict(X="muros", Y="porticos")
    rows, _ = compute_column_shear(source)
    assert {row["Rule"] for row in rows if row["Axis"] == 2} == {"21.6"}
    assert {row["Rule"] for row in rows if row["Axis"] == 3} == {"21.4"}


def test_invalid_branch_count_or_unconfirmed_anchorage_is_rejected():
    source = inputs()
    source["shear"]["columns"][0]["legs2"] = 2.5
    with pytest.raises(ValueError, match="entero"):
        validate_shear_config(source["shear"])
    source["shear"]["columns"] = [settings(mode="verify", s_end_cm=5, s_mid_cm=10, lo_cm=50)]
    with pytest.raises(ValueError, match="anclaje"):
        validate_shear_config(source["shear"])


def test_proven_section_failure_is_not_reported_as_missing_information():
    source = inputs()
    source["col_esfuerzos"][0]["V2"] = 1000
    rows, summary = compute_column_shear(source)
    assert summary[0]["Estado"] == "NO CUMPLE"
    assert next(row for row in rows if row["Axis"] == 2)["Section_Passes"] is False


def test_gravity_scope_uses_imported_shear_without_imposing_a_seismic_mechanism():
    rows, summary = compute_column_shear(inputs("gravedad"))
    assert summary[0]["Estado"] == "CUMPLE"
    assert all(row["Vu_Design"] == row["Vu_Analysis"] and row["Vcap"] is None for row in rows)


def test_surplus_steel_does_not_tighten_the_spacing_limit_when_demand_is_low():
    source = inputs("gravedad")
    source["shear"]["columns"] = [settings(mode="verify", diameter_mm=12.7, legs2=6, legs3=6,
                                            s_end_cm=10, s_mid_cm=10, lo_cm=50, anchorage_confirmed=True)]
    rows, summary = compute_column_shear(source)
    assert summary[0]["Estado"] == "CUMPLE"
    assert any(row["Vs"] > row["Vs_Spacing_Threshold"] for row in rows)
    assert all(row["Vs_Required"] < row["Vs_Spacing_Threshold"] for row in rows)
    assert all(row["S_Applicable_Limit"] >= 10 for row in rows)
