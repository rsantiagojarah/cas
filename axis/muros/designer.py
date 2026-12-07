"""API compatible del motor de muros."""

from axis.muros.single_story import (
    annotations,
    WallDesignResult,
    validate_inputs,
    verify_thickness,
    preliminary_reinforcement,
    check_cracking,
    compression_capacity,
    minimum_reinforcement_check,
    design_flexure,
    _c_approx,
    design_shear,
    _alpha_c,
    _Vc,
    _Vs,
    _capacity_shear,
    _required_rho_h,
    boundary_deformation,
    boundary_stress,
    design_boundary,
    verify_joint,
    design_joint,
    _boundary_deformation_global,
    _boundary_stress_global,
    design_wall,
)
from axis.muros.multistory import design_wall_multi_story
