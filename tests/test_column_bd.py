"""Bd y magnificación con componentes firmadas, sin modelos reales ni datos inventados."""
from copy import deepcopy
import math
import pytest

from axis.columnas.cm import compute_case_cm
from axis.columnas.delta import compute_delta
from axis.columnas.forces import compute_final_forces
from axis.columnas.load_combinations import expand_combination, validate_bd_policy
from axis.columnas.sustained import compute_bd


def force(case="G", p=-118, station=0, step="", un="C1", **extra):
    return dict(Story="S1", Unique_Name=un, Station=station, Output_Case=case, Step_Type=step, Step_Number="",
                P=p, M2=1, M3=1, **extra)


def prop(un="C1", **extra):
    return dict(Story="S1", Unique_Name=un, Bd_Mode="automatic", k=1, lu=400, Ix=100000, Iy=100000,
                Ag=1200, Ec=200000, fc=210, fy=4200, h2=30, h3=40, **extra)


def context(live=0):
    return {"mode": "automatic", "policy": {"live_fraction": live, "case_fractions": {}},
            "combinations": {"G": {"type": 0, "members": [dict(kind=0, name="D", factor=1.4),
                                                           dict(kind=0, name="L", factor=1.7)]}},
            "cases": {"D": dict(type=1, fraction=1), "L": dict(type=1, fraction=live)}}


def sources(station=0, un="C1"):
    return [force("D", -60, station, un=un), force("L", -20, station, un=un)]


def order(un="C1"):
    return [dict(Story="S1", Unique_Name=un, Direction=d, Arriostrado="Si", Ignorar_2do_Orden="No") for d in ("X", "Y")]


@pytest.mark.parametrize("live,expected", [(0, 84/118), (0.25, 92.5/118), (1, 1)])
def test_bd_matches_the_factored_sustained_component_of_the_same_combination(live, expected):
    row = compute_bd([force()], [prop()], context(live), sources())[0]
    assert row["Estado"] == "VERIFICADO" and row["Bd"] == pytest.approx(expected)
    assert row["Pu_total_tf"] == 118 and row["P_sost_ETABS_tf"] < 0
    assert row["Terms"][0]["combination_factor"] == 1.4


def test_nested_combinations_preserve_signs_and_accumulate_repeated_cases_once():
    definitions = {"BASE": {"type": 0, "members": [dict(kind=0, name="D", factor=1), dict(kind=0, name="L", factor=1)]},
                   "G": {"type": 0, "members": [dict(kind=1, name="BASE", factor=1.25), dict(kind=0, name="L", factor=-0.25)]}}
    assert expand_combination("G", definitions) == {"D": 1.25, "L": 1}
    data = context(0.25)
    data["combinations"] = definitions
    row = compute_bd([force(p=-95)], [prop()], data, sources())[0]
    assert row["Pu_sost_tf"] == 80 and row["Bd"] == pytest.approx(80/95)


def test_negative_coefficients_are_summed_before_using_compression_magnitudes():
    data = context(0.25)
    data["combinations"]["G"]["members"] = [dict(kind=0, name="D", factor=0.9), dict(kind=0, name="L", factor=-0.2)]
    row = compute_bd([force(p=-50)], [prop()], data, sources())[0]
    assert row["P_sost_ETABS_tf"] == -53 and row["Bd"] == pytest.approx(1.06)
    # No se limita silenciosamente a 1 ni se toma abs() de cada sumando.


@pytest.mark.parametrize("change", ["missing_station", "different_column", "duplicate", "wrong_total", "unknown_fraction"])
def test_incomplete_or_incoherent_source_data_remains_pending(change):
    data, cases, demand = context(), sources(), force()
    if change == "missing_station":
        demand["Station"] = 3
    elif change == "different_column":
        demand["Unique_Name"] = "C2"
    elif change == "duplicate":
        cases.append(deepcopy(cases[0]))
    elif change == "wrong_total":
        demand["P"] = -110
    else:
        data["cases"]["L"] = {"type": 1, "error": "Fracción viva no declarada"}
    row = compute_bd([demand], [prop(demand["Unique_Name"])], data, cases)[0]
    assert row["Estado"] == "SIN VERIFICAR" and row["Bd"] is None and row["Motivo"]


@pytest.mark.parametrize("kind", [1, 2, 3, 4])
def test_nonadditive_combinations_are_not_assumed_to_be_linear(kind):
    data = context()
    data["combinations"]["G"]["type"] = kind
    assert compute_bd([force()], [prop()], data, sources())[0]["Estado"] == "SIN VERIFICAR"


def test_cyclic_combinations_and_bad_criteria_are_rejected():
    with pytest.raises(ValueError, match="cíclica"):
        expand_combination("G", {"G": {"type": 0, "members": [dict(kind=1, name="G", factor=1)]}})
    for value in (-0.01, 1.1, float("nan"), True):
        with pytest.raises(ValueError):
            validate_bd_policy({"live_fraction": value})


def test_a_noncompressive_demand_does_not_require_a_fictitious_bd():
    rows = [force(p=10), force(p=0, station=3)]
    bd = compute_bd(rows, [prop()], {}, [])
    assert all(row["Bd"] is None and row["Bd_Source"].startswith("no aplica") for row in bd)
    cm = compute_case_cm(rows, order())
    delta = compute_delta([prop()], cm, rows, order(), bd_results=bd)
    assert all(row["Estado"] == "VERIFICADO" and row["Delta_X"] == row["Delta_Y"] == 1 for row in delta)


def test_each_combination_and_station_uses_its_own_bd_ei_and_delta():
    data = context()
    data["combinations"]["H"] = {"type": 0, "members": [dict(kind=0, name="D", factor=0.9)]}
    rows = [force(), force("H", -54)]
    bd = compute_bd(rows, [prop()], data, sources())
    cm = compute_case_cm(rows, order())
    delta = compute_delta([prop()], cm, rows, order(), bd_results=bd)
    expected = [84/118, 1]
    for calculated, value, demand in zip(delta, expected, rows):
        ei = 0.4*200000*100000/(1+value)
        pc = math.pi**2*ei/400**2
        assert calculated["Bd"] == pytest.approx(value) and calculated["EI_X"] == pytest.approx(ei)
        assert calculated["Delta_X"] == pytest.approx(1/(1-(-demand["P"]*1000)/(0.75*pc)))
    amplified = compute_final_forces(rows, delta)
    assert amplified[0]["M3"] != amplified[1]["M3"] and amplified[0]["P"] == -118
    assert amplified[0]["Bd"] == pytest.approx(expected[0])


def test_spectral_max_min_uses_actual_total_p_and_a_common_safe_magnification_bound():
    data = context()
    data["combinations"]["G"]["members"].append(dict(kind=0, name="SX", factor=1))
    data["cases"]["SX"] = dict(type=4, fraction=0)
    rows = [force(p=-50, step="Max"), force(p=-118, step="Min")]
    bd = compute_bd(rows, [prop()], data, sources())
    assert [row["Bd"] for row in bd] == pytest.approx([84/50, 84/118])
    delta = compute_delta([prop()], compute_case_cm(rows, order()), rows, order(), bd_results=bd)
    assert all(row["Governing_Step"] == "Min" and row["Bd"] == pytest.approx(84/118) for row in delta)
    assert delta[0]["Delta_X"] == delta[1]["Delta_X"]
    assert all(row["Estado"] == "VERIFICADO" for row in delta)
    incomplete = compute_delta([prop()], compute_case_cm(rows[:1], order()), rows[:1], order(), bd_results=bd[:1])
    assert incomplete[0]["Estado"] == "SIN VERIFICAR"


def test_pending_or_duplicate_bd_never_borrows_another_combination_or_column_factor():
    rows = [force(), force("BAD", -100)]
    bd = compute_bd(rows, [prop()], context(), sources())
    delta = compute_delta([prop()], compute_case_cm(rows, order()), rows, order(), bd_results=bd)
    amplified = compute_final_forces(rows, delta)
    assert amplified[0]["Estado"] == "VERIFICADO" and amplified[1]["Estado"] == "SIN VERIFICAR"
    repeated = compute_delta([prop()], compute_case_cm(rows, order()), rows[:1], order(), bd_results=[bd[0], bd[0]])
    assert repeated[0]["Estado"] == "SIN VERIFICAR"


def test_sway_frames_remain_outside_the_implemented_axial_bd_method():
    rows = [force()]
    stability = [dict(value, Arriostrado="No") for value in order()]
    bd = compute_bd(rows, [prop()], context(), sources())
    delta = compute_delta([prop()], compute_case_cm(rows, stability), rows, stability, bd_results=bd)
    assert delta[0]["Estado"] == "SIN VERIFICAR" and "arriostrado" in delta[0]["Motivo"]
