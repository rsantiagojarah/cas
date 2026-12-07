"""Regresiones de cálculo: no dependen de una sesión ETABS."""

import pytest
from axis.core.exceptions import InvalidInput
from axis.muros.models import WallGeometry, WallMaterials, WallLoads, Reinforcement, StoryData
from axis.muros.designer import (
    design_flexure,
    verify_thickness,
    boundary_stress,
    design_wall,
    check_cracking,
    _c_approx,
    compression_capacity,
    design_wall_multi_story,
    verify_joint,
)


@pytest.fixture
def section():
    return WallGeometry(400, 200, 15), WallMaterials(210, 4200, 4200)


def test_manual_capacity_must_resist_the_demand(section):
    g, m = section
    result = design_flexure(g, m, WallLoads(-10000, 0, 10_000_000, Mn_manual=1_000_000), Reinforcement())
    assert result.ok is False


def test_without_reinforcement_geometry_or_a_diagram_flexure_is_pending(section):
    g, m = section
    result = design_flexure(g, m, WallLoads(-10000, 0, 1), Reinforcement())
    assert result.ok is False and result.evaluated is False


def test_compression_is_negative_in_boundary_checks(section):
    g, m = section
    compression = boundary_stress(g, m, WallLoads(-130000, 0, 0))
    tension = boundary_stress(g, m, WallLoads(130000, 0, 0))
    assert compression.requires is True
    assert compression.details["sigma_max"] == pytest.approx(43.33)
    assert tension.requires is False


def test_cracking_moment_increases_with_compression_and_decreases_with_tension(section):
    g, m = section
    values = []
    for p in (-100000, 0, 100000):
        loads = WallLoads(p, 0, 0, Mn_manual=100_000_000)
        f = check_cracking(g, m, design_flexure(g, m, loads, Reinforcement()), p)
        values.append(f.Mcr)
    assert values[0] > values[1] > values[2]
    assert values[0] == pytest.approx(6231608.682571221)


def test_thickness_checks_support_height_and_absolute_minimum(section):
    g, _ = section
    assert verify_thickness(g)[0] is False
    assert verify_thickness(WallGeometry(300, 200, 15))[0] is True
    assert verify_thickness(WallGeometry(300, 200, 19, is_basement=True))[0] is False


def test_high_shear_updates_vertical_steel_in_authoritative_result(section):
    g, m = section
    r = design_wall("TEST", g, m, WallLoads(-10000, 40000, 1_000_000), vu_for_min_steel=40000, vu_cap_demand=40000)
    assert r.reinforcement.rho_v >= 0.0025
    assert r.reinforcement.rho_v >= r.reinforcement.rho_h


def test_joint_respects_zero_or_explicit_steel_instead_of_redesigning_it(section):
    g, m = section
    zero = design_wall("TEST", g, m, WallLoads(-10000, 40000, 1), joint_Av=0)
    provided = design_wall("TEST", g, m, WallLoads(-10000, 40000, 1), joint_Av=100)
    assert zero.joint.Av == 0
    assert zero.joint.ok is False
    assert provided.joint.Av == 100


def test_tension_does_not_create_contact_compression(section):
    g, m = section
    assert verify_joint(g, m, WallLoads(10000, 0, 0), 1, 0).phi_Vn_joint == 0


def test_unknown_c_is_not_estimated_and_a_large_supplied_c_is_not_truncated(section):
    g, m = section
    with pytest.raises(InvalidInput, match="Falta c"):
        _c_approx(g, m, WallLoads(-100000, 0, 0), Reinforcement())
    assert _c_approx(g, m, WallLoads(-100000, 0, 0, c=300), Reinforcement()) == 300


def test_compression_uses_phi_070_and_each_story_height():
    g, m = WallGeometry(300, 400, 20), WallMaterials(210, 4200, 4200)
    expected = 0.55 * 0.70 * 210 * 8000 * (1 - (300 / 640) ** 2)
    assert compression_capacity(g, m) == pytest.approx(expected)
    result = design_wall_multi_story("TEST", 400, 20, m, [StoryData(1, 300, -1000, 1, 1), StoryData(2, 300, -1000, 1, 1)])
    assert result.compression_phi_Pn == pytest.approx(expected)


@pytest.mark.parametrize("bad", [float("nan"), float("inf")])
def test_nonfinite_loads_are_rejected(section, bad):
    g, m = section
    with pytest.raises(InvalidInput):
        design_wall("TEST", g, m, WallLoads(bad, 1, 1))
