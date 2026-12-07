"""Fachada de diseño: cálculo, estados y exportación usan los mismos resultados."""

from __future__ import annotations

from axis.muros.models import WallDesignResult
from axis.muros.checks import (
    validate_inputs,
    verify_thickness,
    preliminary_reinforcement,
    check_cracking,
    compression_capacity,
    minimum_reinforcement_check,
)
from axis.muros.flexure import design_flexure, _c_approx
from axis.muros.shear import design_shear, _alpha_c, _Vc, _Vs, _capacity_shear, _required_rho_h
from axis.muros.boundaries import boundary_deformation, boundary_stress, design_boundary
from axis.muros.joints import verify_joint, design_joint
from axis.muros.boundary_global import _boundary_deformation_global, _boundary_stress_global


def design_wall(
    nombre,
    geo,
    mat,
    loads,
    boundary_method=None,
    joint_Av=None,
    joint_mu=1.0,
    R=None,
    vu_cap_demand=None,
    hm_for_Vc=None,
    vu_for_min_steel=None,
    nu_junta_kg=None,
):
    validate_inputs(geo, mat, loads)
    geom_ok, message = verify_thickness(geo)
    reinf = preliminary_reinforcement(geo, mat, loads)
    flex = design_flexure(geo, mat, loads, reinf)
    shear, reinf = design_shear(
        geo,
        mat,
        loads,
        reinf,
        flex,
        R=R,
        vu_cap_demand=vu_cap_demand,
        hm_for_Vc=hm_for_Vc,
        vu_for_min_steel=vu_for_min_steel,
    )
    demand = vu_for_min_steel if vu_for_min_steel is not None else abs(loads.Vu)
    joint = design_joint(geo, mat, loads, demand, reinf, joint_Av, joint_mu, nu_junta_kg)
    flex = check_cracking(geo, mat, flex, loads.Pu)
    boundary = design_boundary(geo, mat, loads, reinf, boundary_method)
    axial_capacity = compression_capacity(geo, mat)
    # 14.5.2 es una comprobación auxiliar de compresión centrada, no sustituye P-M.
    centered = abs(loads.Mu) < 1e-9 and loads.Pu < 0
    axial_ok = -loads.Pu <= axial_capacity if centered else None
    return WallDesignResult(nombre, geom_ok, message, flex, shear, reinf, boundary, joint, axial_capacity, axial_ok)
