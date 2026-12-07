"""Regresiones independientes: equilibrio Whitney, signos, huecos y convergencia geométrica."""

import math
import numpy as np
import pytest
from axis.sections.models import Section, Bar, beta1, reduction
from axis.sections.geometry import properties
from axis.sections.fibers import FiberSection
from axis.sections.surface import generate_surface, moment_capacity
from axis.sections.load_state import solve_load
from axis.interaction import InteractionSurface


def rectangle():
    outer = ((-20, -15), (20, -15), (20, 15), (-20, 15))
    bars = tuple(Bar(x, y, 2, str(i)) for i, (x, y) in enumerate(((-15, -10), (-15, 10), (15, -10), (15, 10))))
    return Section("R", ((outer, ()),), bars, 210, 4200)


def test_area_centroid_and_product_of_inertia_are_exact():
    result = properties(rectangle())
    assert result["area_cm2"] == pytest.approx(1200)
    assert result["centroid_cm"] == pytest.approx([0, 0])
    assert result["inertia_cm4"] == pytest.approx(np.diag([160000, 90000]))
    assert result["steel_cm2"] == pytest.approx(4 * math.pi)


def test_fiber_equilibrium_matches_independent_whitney_hand_calculation():
    engine = FiberSection(rectangle(), 12)
    nominal, _ = engine.nominal(10, 0)
    area = 30 * 8.5
    concrete = 0.85 * 210 * (area - 2 * math.pi)
    steel = 2 * math.pi * (3000 - 4200)
    first = 0.85 * 210 * (area * 15.75 - 2 * math.pi * 15) + 2 * math.pi * 15 * (3000 + 4200)
    assert nominal == pytest.approx([-(concrete + steel) / 1000, 0, first / 100000], abs=1e-8)


def test_etabs_moment_directions_and_rotated_compression_faces():
    engine = FiberSection(rectangle(), 15)
    positive = engine.nominal(10, 0)[0]
    reverse = engine.nominal(10, math.pi)[0]
    weak = engine.nominal(10, math.pi / 2)[0]
    assert positive[2] > 0 and reverse[2] < 0 and weak[1] < 0
    assert positive[0] == pytest.approx(reverse[0])
    assert positive[2] == pytest.approx(-reverse[2])


def test_exact_partial_fiber_integration_conserves_strength_when_refined():
    coarse, fine = FiberSection(rectangle(), 20), FiberSection(rectangle(), 4)
    for c, angle in ((7, 0.13), (20, 1.2), (50, 3.7)):
        assert coarse.nominal(c, angle)[0] == pytest.approx(fine.nominal(c, angle)[0], abs=1e-8)


def test_e060_materials_and_reduction_are_not_aci_defaults():
    assert beta1(28 / 0.0980665) == pytest.approx(0.85)
    assert beta1(42 / 0.0980665) == pytest.approx(0.75)
    assert beta1(60 / 0.0980665) == pytest.approx(0.65)
    assert reduction(0, 100000, 210, 1200) == 0.90
    assert reduction(36000, 100000, 210, 1200) == pytest.approx(0.70)
    phi = reduction(10000, 100000, 210, 1200)
    assert phi == pytest.approx(0.9 - 0.2 * (phi * 10000) / (0.1 * 210 * 1200))


def test_generated_surfaces_close_at_real_axial_limits_and_include_all_signs():
    engine = FiberSection(rectangle(), 15)
    points = generate_surface(engine, 12, 15, True)
    surface = InteractionSurface(points)
    assert surface.p_bounds() == pytest.approx((-0.8 * 0.70 * engine.p0, 0.90 * engine.pt))
    assert surface.demand_ratio(-2, 1, 1) < 1
    assert math.isinf(surface.demand_ratio(-engine.axial_cap - 1, 0, 0))
    assert min(p["m2"] for p in points) < 0 < max(p["m2"] for p in points)


def test_neutral_axis_is_solved_for_capacity_and_load_separately():
    engine = FiberSection(rectangle(), 5)
    capacity = moment_capacity(engine, -5, 0, 3)
    c = capacity["c_cm"]
    vector = engine.nominal(c, math.radians(capacity["normal_angle_deg"]))[0]
    assert vector[0] == pytest.approx(-5, abs=1e-6)
    assert vector[1] == pytest.approx(0, abs=1e-5)
    assert vector[2] == pytest.approx(capacity["moment_tf_m"], rel=1e-5)
    demand = solve_load(engine, [-5, 0, 3])
    assert demand["evaluated"] and demand["residual"] < 1e-6
    assert demand["c_cm"] > 0 and abs(demand["c_cm"] - c) > 0.1
    assert solve_load(engine, [5, 0, 0])["c_cm"] is None


def test_asymmetric_reinforcement_is_never_reflected_to_other_quadrants():
    source = rectangle()
    section = Section("A", source.regions, source.bars + (Bar(12, 0, 2, "extra"),), 210, 4200)
    engine = FiberSection(section, 10)
    plus = moment_capacity(engine, -5, 0, 1)["moment_tf_m"]
    minus = moment_capacity(engine, -5, 0, -1)["moment_tf_m"]
    assert abs(plus - minus) > 0.1


def test_holes_and_concave_sections_preserve_area_and_reject_bad_bars():
    outer = ((0, 0), (60, 0), (60, 20), (20, 20), (20, 60), (0, 60))
    hole = ((4, 25), (10, 25), (10, 35), (4, 35))
    s = Section("L", ((outer, (hole,)),), (Bar(5, 5, 1, "a"), Bar(50, 10, 1, "b")), 210, 4200)
    assert properties(s)["area_cm2"] == pytest.approx(1940)
    engine = FiberSection(s, 12)
    assert engine.fiber_areas.sum() == pytest.approx(1940)
    with pytest.raises(ValueError, match="fuera"):
        properties(Section("bad", s.regions, (Bar(6, 30, 1),), 210, 4200))
    with pytest.raises(ValueError, match="duplicadas"):
        properties(Section("bad", s.regions, (Bar(5, 5, 1), Bar(5, 5, 1)), 210, 4200))
