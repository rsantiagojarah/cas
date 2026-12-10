"""La junta reserva resistencia de diseño para tracción antes de resistir corte."""

import pytest
from axis.muros.models import WallGeometry, WallMaterials, WallLoads, Reinforcement
from axis.muros.joints import verify_joint, design_joint
from axis.muros.constants import RNE


@pytest.mark.parametrize("shear", [0, 1, 1000])
def test_insufficient_tension_steel_never_passes_even_without_shear(shear):
    result = verify_joint(WallGeometry(300, 120, 25), WallMaterials(210, 4200, 4200), WallLoads(10000, shear, 0), shear, 1)
    assert result.ok is False


def test_shear_uses_design_resistance_remaining_after_tension():
    geo, mat = WallGeometry(300, 120, 25), WallMaterials(210, 4200, 4200)
    phi = RNE.PHI_JOINT_FRICTION
    expected = phi * 10 * 4200 - 10000
    loads = WallLoads(10000, expected, 0)
    result = verify_joint(geo, mat, loads, expected, 10)
    assert result.phi_Vn_joint == pytest.approx(expected)
    assert result.ok is True
    assert verify_joint(geo, mat, loads, expected + 1, 10).ok is False


def test_automatic_joint_design_covers_combined_shear_and_tension():
    geo, mat = WallGeometry(300, 120, 25), WallMaterials(210, 4200, 4200)
    reinforcement = Reinforcement(0.002, 0.0015)
    result = design_joint(geo, mat, WallLoads(30000, 20000, 0), 20000, reinforcement)
    assert result.ok is True
    assert result.Av == pytest.approx((30000 + 20000) / (RNE.PHI_JOINT_FRICTION * 4200))
