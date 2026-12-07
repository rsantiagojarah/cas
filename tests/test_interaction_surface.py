"""Geometrías de capacidad conocidas; signos ETABS y ejes sin simetría supuesta."""

import copy
import math
import pytest
from axis.interaction import InteractionSurface
from axis.muros.coordinates import transform_demand


def diamond(m3_positive=10, m3_negative=10, m2_positive=1, m2_negative=1):
    points = []
    for angle, m2, m3 in ((0, 0, m3_positive), (90, m2_positive, 0), (180, 0, -m3_negative), (270, -m2_negative, 0)):
        for p, factor in ((-100, 0), (0, 1), (30, 0)):
            points.append(dict(angle=angle, p=p, m2=m2 * factor, m3=m3 * factor))
    return points


def test_biaxial_intersection_uses_vectors_instead_of_interpolated_magnitudes():
    surface = InteractionSurface(diamond())
    assert surface.get_moment_nominal(0, 45) == pytest.approx(math.sqrt(2) / 1.1)
    assert surface.demand_ratio(0, 2, 2) == pytest.approx(2.2)


@pytest.mark.parametrize(
    "p,m2,m3,ratio",
    [
        (-50, 0, 0, 0.5),
        (15, 0, 0, 0.5),
        (0, 0, 5, 0.5),
        (0, 0, -1, 0.5),
        (0, 0.5, 0, 0.5),
        (0, -1.5, 0, 0.5),
        (-50, 0.25, 0, 0.75),
        (0, 0, 0, 0),
    ],
)
def test_asymmetric_surface_preserves_all_force_signs(p, m2, m3, ratio):
    surface = InteractionSurface(diamond(m3_negative=2, m2_negative=3))
    assert surface.demand_ratio(p, m2, m3) == pytest.approx(ratio)


def test_curve_label_is_not_the_direction_of_the_resultant_moment():
    points = diamond()
    for p in points:
        p["angle"] = (p["angle"] + 37) % 360
    surface = InteractionSurface(points)
    assert surface.get_moment_nominal(0, 0) == pytest.approx(10)
    assert surface.get_moment_nominal(0, 90) == pytest.approx(1)


def test_no_clipping_of_axial_demand_even_if_old_clamp_flag_is_passed():
    surface = InteractionSurface(diamond())
    assert math.isinf(surface.demand_ratio(-1000, 0, 0))
    for flag in (False, True):
        with pytest.raises(ValueError, match="fuera"):
            surface.get_moment_nominal(-1000, 0, clamp_p=flag)


def test_imported_points_are_unchanged_and_no_half_surface_is_mirrored():
    points = diamond()
    original = copy.deepcopy(points)
    InteractionSurface(points)
    assert points == original
    with pytest.raises(ValueError, match="Cobertura"):
        InteractionSurface([p for p in points if p["angle"] <= 180])


@pytest.mark.parametrize("key", ["p", "m2", "m3", "angle"])
def test_non_finite_capacity_data_is_rejected(key):
    points = diamond()
    points[1][key] = float("nan")
    with pytest.raises(ValueError, match="finitos"):
        InteractionSurface(points)


def test_explicit_change_of_reference_preserves_axial_sign_and_rotates_both_moments():
    assert transform_demand(-10, 2, -3, rotation_deg=90) == pytest.approx((-10, -3, -2))
    assert transform_demand(-10, 2, -3, d2_m=0.2, d3_m=0.1) == pytest.approx((-10, 3, -5))
