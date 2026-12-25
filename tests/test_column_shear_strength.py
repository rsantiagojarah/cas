"""Ecuaciones SI, conversión a tf/cm, mínimos, signos y límites independientes."""
import math
import pytest
from axis.columnas.shear_strength import shear_strength, required_steel, provided_strength, torsion_screen
from axis.columnas.shear_detailing import detailing


def test_vc_compression_uses_tf_to_newtons_and_cm2_to_mm2():
    result = shear_strength(210, 4200, 1200, 40, 24, -100)
    fc = 210*.0980665
    expected = .17*math.sqrt(fc)*(1+100*9806.65/(14*120000))*400*240/9806.65
    assert result["Vc"] == pytest.approx(expected)
    assert result["Phi"] == .85
    assert result["Vs_Max"] == pytest.approx(.66*math.sqrt(fc)*400*240/9806.65)
    assert result["Av_s_Min"] == pytest.approx(max(.062*math.sqrt(fc), .35)*400/(4200*.0980665)/10)


@pytest.mark.parametrize("pressure", [1, 100])
def test_axial_tension_never_increases_concrete_resistance(pressure):
    assert shear_strength(210, 4200, 1200, 40, 24, pressure)["Vc"] == 0


def test_fyt_and_concrete_square_root_have_normative_limits():
    result = shear_strength(1000, 9000, 1200, 40, 24, 0)
    assert result["fyt_Used"] == pytest.approx(420/.0980665)
    assert result["Vc"] == pytest.approx(.17*8.3*400*240/9806.65)


def test_section_failure_cannot_be_repaired_by_arbitrarily_large_steel():
    strength = shear_strength(210, 4200, 1200, 40, 24, 0)
    required = required_steel(1000, strength, 24)
    supplied = provided_strength(100, 1, 24, strength)
    assert required["Section_Passes"] is False
    assert supplied["Vs_Credited"] == strength["Vs_Max"]
    assert supplied["Phi_Vn"] < 1000


def test_zero_concrete_is_an_explicit_conservative_criterion():
    assert shear_strength(210, 4200, 1200, 40, 24, -100, zero_concrete=True)["Vc"] == 0


def test_confinement_uses_outside_core_area_and_transverse_centerline_width():
    geometry = dict(h2=30, h3=40, d2=24, d3=32, db_min_mm=12.7, db_max_mm=12.7,
                    Ag=1200, Ach=24*34, cover_cm=3, clear_height_cm=300)
    settings = dict(diameter_mm=10, hx2_cm=20, hx3_cm=20)
    strength = shear_strength(210, 4200, 1200, 40, 24, -100)
    result = detailing(geometry, settings, "21.6", 2, strength, required_steel(10, strength, 24))
    expected = max(.3*(1200/(24*34)-1), .09)*(40-6-1)*210/4200
    assert result["Ash_s_Required"] == pytest.approx(expected)
    assert result["S_End_Limit"] == pytest.approx(min(10, 6*1.27, 30/3))
    assert result["Lo_Required"] == 50


def test_torsion_threshold_uses_the_same_axial_row_and_preserves_sign():
    geometry = dict(Ag=1200, h2=30, h3=40)
    rows = [dict(P=-100, T=.01), dict(P=100, T=.01)]
    result = torsion_screen(rows, geometry, 210)
    assert result["checks"][0]["Limit"] > result["checks"][1]["Limit"]
    assert torsion_screen([dict(P=-100, T=100)], geometry, 210)["passes"] is False
