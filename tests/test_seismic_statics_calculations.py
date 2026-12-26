"""Oráculos de equilibrio, mínimo, signos y combinaciones sin dependencia de ETABS."""

import math
import pytest

from axis.sismico.estaticos_calculos import floor_forces, load_patterns
from axis.sismico.estaticos_combinaciones import signed_combinations


STORIES = {"Techo": {"elevation_m": 12}, "Piso bajo": {"elevation_m": 3},
           "Nivel C": {"elevation_m": 9}, "Nivel B": {"elevation_m": 6}}
SHEARS = dict(zip(("Piso bajo", "Nivel B", "Nivel C", "Techo"), (100, 80, 50, 20)))


def calculate(shears=None, static=150, ia=1):
    return floor_forces(STORIES, shears or SHEARS, static, direction="X", ia=ia, ip=1)


def test_floor_differences_reproduce_all_story_shears_and_minimum():
    result = calculate()
    assert [row["story"] for row in result["rows"]] == ["Piso bajo", "Nivel B", "Nivel C", "Techo"]
    assert [row["force_tf"] for row in result["rows"]] == pytest.approx([24, 36, 36, 24])
    assert result["target_base_tf"] == 120
    for index, row in enumerate(result["rows"]):
        assert math.fsum(item["force_tf"] for item in result["rows"][index:]) == pytest.approx(row["target_shear_tf"])


def test_already_scaled_results_are_not_scaled_twice_or_reduced():
    result = calculate({name: shear * 1.2 for name, shear in SHEARS.items()})
    assert result["adjustment"] == 1
    assert result["target_base_tf"] == 120
    assert calculate(static=100)["adjustment"] == 1


def test_irregular_minimum_reuses_ninety_percent_rule():
    result = calculate(ia=.8)
    assert result["minimum"]["umbral"] == .9
    assert result["target_base_tf"] == 135


def test_negative_base_cut_sign_is_preserved_as_an_envelope_magnitude():
    assert calculate(static=-150)["target_base_tf"] == 120


@pytest.mark.parametrize("shears,static,ia", [({"Techo": 20}, 150, 1),
    ({**SHEARS, "Nivel B": 120}, 150, 1), ({**SHEARS, "Piso bajo": 0}, 150, 1),
    ({**SHEARS, "Nivel C": float("nan")}, 150, 1), (SHEARS, None, 1), (SHEARS, 0, 1), (SHEARS, 150, 1.2)])
def test_incomplete_invalid_or_nonmonotonic_patterns_are_not_approved(shears, static, ia):
    with pytest.raises(ValueError):
        calculate(shears, static, ia)


def test_torsion_uses_global_right_hand_rule_without_extra_eccentricity():
    directions = {"X": calculate(), "Y": floor_forces(STORIES, SHEARS, 150, direction="Y", ia=1, ip=1)}
    diaphragms = {name: dict(name="D1", width_x_m=10, width_y_m=8) for name in STORIES}
    patterns = load_patterns(directions, diaphragms)
    x = patterns["CAS_ES_X_EP"]["loads"][0]
    y = patterns["CAS_ES_Y_EP"]["loads"][0]
    assert (x["fx_tf"], x["fy_tf"], x["mz_tfm"]) == pytest.approx((24, 0, -9.6))
    assert (y["fx_tf"], y["fy_tf"], y["mz_tfm"]) == pytest.approx((0, 24, 12))
    assert patterns["CAS_ES_X_EM"]["loads"][0]["mz_tfm"] == pytest.approx(9.6)
    assert patterns["CAS_ES_X_E0"]["loads"][0]["mz_tfm"] == 0


def test_signed_combinations_keep_gravity_and_all_orthogonal_signs():
    patterns = {name: dict(direction=axis) for axis in ("X", "Y") for name in (f"CAS_ES_{axis}_E0",)}
    source = {"U": dict(type=0, members=[dict(kind=0, name="Dead", factor=.9), dict(kind=0, name="SPX", factor=1)])}
    combos = signed_combinations(source, {"X": "SPX", "Y": "SPY"}, patterns)
    assert len(combos) == 4
    assert {tuple(member["factor"] for member in combo["members"][1:]) for combo in combos.values()} == {
        (1, .3), (1, -.3), (-1, .3), (-1, -.3)}
    assert all(combo["members"][0] == dict(kind=0, name="Dead", factor=.9) for combo in combos.values())


def test_no_second_orthogonal_combination_is_silently_applied():
    source = {"U": dict(type=0, members=[dict(kind=0, name="SPX", factor=1), dict(kind=0, name="SPY", factor=.3)])}
    with pytest.raises(ValueError, match="un solo caso"):
        signed_combinations(source, {"X": "SPX", "Y": "SPY"}, {})
