"""Comprobaciones rectangulares: cm, kgf, kgf/cm² y kgf·cm; P<0 compresión."""

import math
from axis.core.exceptions import InvalidInput
from axis.muros.constants import RNE as C
from axis.muros.models import Reinforcement


def validate_inputs(geo, mat, loads):
    for key, value in (("hm", geo.hm), ("lm", geo.lm), ("t", geo.t), ("fc", mat.fc), ("fy", mat.fy), ("fyt", mat.fyt)):
        if not math.isfinite(value) or value <= 0:
            raise InvalidInput(f"{key} debe ser finito y positivo.")
    for value in (loads.Pu, loads.Mu, loads.Vu):
        if not math.isfinite(value):
            raise InvalidInput("P, M y V deben ser finitos.")
    for key in ("c", "delta_u", "Mn_manual"):
        value = getattr(loads, key)
        if value is not None and (not math.isfinite(value) or value < 0):
            raise InvalidInput(f"{key} debe ser finito y no negativo.")


def thickness_limits(geo):
    absolute = C.MIN_T_BASEMENT if geo.is_basement else C.MIN_T_GENERAL
    minimum = max(absolute, geo.hm / C.THICKNESS_RATIO)
    return dict(absolute_cm=absolute, height_over_25_cm=geo.hm / C.THICKNESS_RATIO, minimum_cm=minimum)


def verify_thickness(geo):
    limits = thickness_limits(geo)
    absolute, minimum = limits["absolute_cm"], limits["minimum_cm"]
    ok = geo.t >= minimum
    return (
        ok,
        f"t={geo.t:.1f} cm; mínimo=max({absolute:g}, hm/25)={minimum:.1f} cm -> {'CUMPLE' if ok else 'NO CUMPLE'}",
    )


def minimum_reinforcement_check(geo, mat, loads, rho_h=None, hm=None):
    threshold = C.SHEAR_COEF_1 * mat.sqrt_fc * geo.Acw
    high = abs(loads.Vu) >= threshold
    rh, rv = (0.0025, 0.0025) if high else (0.002, 0.0015)
    if high:
        ratio = (hm if hm is not None else geo.hm) / geo.lm
        rv = max(rv, 0.0025 + 0.5 * (2.5 - ratio) * (max(rh, rho_h or rh) - 0.0025))
        if ratio <= 2:
            rv = max(rv, rho_h or rh)
    return {"Vu": abs(loads.Vu), "umbral": threshold, "Vu_mayor": high, "rho_h_min": rh, "rho_v_min": rv}


def preliminary_reinforcement(geo, mat, loads):
    limits = minimum_reinforcement_check(geo, mat, loads)
    return Reinforcement(limits["rho_h_min"], limits["rho_v_min"])


def cracking_moment(geo, mat, pu):
    # Sigma de tracción = P/Ag + M/S. Compresión negativa incrementa Mcr.
    return max(0.0, (2 * mat.sqrt_fc - pu / geo.Acw) * geo.Sg)


def check_cracking(geo, mat, flex, Pu):
    flex.Mcr = cracking_moment(geo, mat, Pu)
    flex.cracking_ok = (flex.phi * flex.Mn >= flex.Mcr) if flex.evaluated else None
    return flex


def compression_capacity(geo, mat, k=1.0):
    if not math.isfinite(k) or k <= 0:
        raise InvalidInput("k debe ser finito y positivo.")
    factor = max(0.0, 1.0 - (k * geo.hm / (32 * geo.t)) ** 2)
    return C.COMPRESSION_FACTOR * C.PHI_COMPRESSION * mat.fc * geo.Acw * factor
