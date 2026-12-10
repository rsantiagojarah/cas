"""Cálculos de muros; P de ETABS negativo a compresión."""

from __future__ import annotations
import math
from typing import Optional
from axis.core.exceptions import InvalidInput
from axis.muros.constants import RNE as C
from axis.muros.models import (
    WallGeometry,
    WallMaterials,
    WallLoads,
    Reinforcement,
    FlexureResult,
    ShearResult,
    BoundaryResult,
    StoryData,
    StoryDesignResult,
    MultiStoryResult,
)
from axis.muros.checks import minimum_reinforcement_check


def _alpha_c(hm: float, lm: float) -> float:
    """Coeficiente αc según Art. 11.10.5."""
    r = hm / lm if lm > 0 else 0.0
    if r <= 1.5:
        return 0.80
    if r >= 2.0:
        return 0.53
    return 0.80 + (r - 1.5) * (0.53 - 0.80) / 0.5


def concrete_shear(geo, mat, Pu, height=None):
    """Resultado y desarrollo de Vc en una única fuente para cálculo y reportes."""
    hm_alpha = height if height is not None else geo.hm
    ac = _alpha_c(hm_alpha, geo.lm)
    initial = geo.Acw * ac * mat.sqrt_fc
    factor = max(0.0, 1.0 - Pu / (35.0 * geo.Acw)) if Pu > 0 else 1.0
    return dict(height_cm=hm_alpha, length_cm=geo.lm, ratio_h_l=hm_alpha / geo.lm, alpha_c=ac,
                Vc_initial_kg=initial, tension_factor=factor, Vc_kg=initial * factor)


def _Vc(geo: WallGeometry, mat: WallMaterials, Pu: float, hm_for_alpha_c: Optional[float] = None) -> float:
    return concrete_shear(geo, mat, Pu, hm_for_alpha_c)["Vc_kg"]


def _Vs(geo: WallGeometry, mat: WallMaterials, reinf: Reinforcement) -> float:
    """Resistencia al corte del acero Vs = Acw · ρh · fyt."""
    return geo.Acw * reinf.rho_h * mat.fyt


def _capacity_shear(Vu: float, Mn: float, Mua: float, R: float | None = None) -> float:
    """Cortante amplificado por capacidad (Art. 21.9.5.3 E.060). Factor = min(Mn/Mua, R)."""
    if Mua <= 0:
        return Vu
    R_val = R if R is not None else C.R
    ratio = max(1.0, min(Mn / Mua, R_val))  # Mn/Mua ≤ R
    return Vu * ratio


def _required_rho_h(
    geo: WallGeometry,
    mat: WallMaterials,
    Vu_cap: float,
    Vc: float,
    rho_h_min: float,
) -> float:
    """Cuantía horizontal requerida cuando φVn < Vu_cap.

    Siempre respeta como mínimo rho_h_min (caso 1: 0.002 ; caso 2: 0.0025).
    """
    Vn_req = Vu_cap / C.PHI_SHEAR
    Vs_req = Vn_req - Vc
    if Vs_req <= 0:
        return rho_h_min
    rho = Vs_req / (geo.Acw * mat.fyt) if (geo.Acw * mat.fyt) > 0 else 0.0
    return max(rho, rho_h_min)


def design_shear(
    geo: WallGeometry,
    mat: WallMaterials,
    loads: WallLoads,
    reinf: Reinforcement,
    flex: FlexureResult,
    R: float | None = None,
    vu_cap_demand: float | None = None,
    hm_for_Vc: float | None = None,
    vu_for_min_steel: float | None = None,
) -> tuple[ShearResult, Reinforcement]:
    """Diseño completo a corte con amplificación por capacidad.

    Si φVn < Vu_cap, ajusta automáticamente ρh y recalcula.
    Factor = min(Mn/Mua, R); R por defecto desde constantes.
    Si vu_cap_demand está dado (kg), se usa como Vu_cap en vez de calcularlo.
    Si hm_for_Vc está dado (cm, altura desde nivel hasta tope), se usa para αc en Vc.
    vu_for_min_steel: cortante para 11.10.7/11.10.8 (ej. máx. Vua TABLA 4); si None se usa Vu_cap (no recomendado).
    """
    if R is not None and (not math.isfinite(R) or R < 1):
        raise InvalidInput("R debe ser finito y no menor que uno.")
    if vu_cap_demand is not None and (not math.isfinite(vu_cap_demand) or vu_cap_demand < 0):
        raise InvalidInput("Vu_cap debe ser finito y no negativo.")
    Vu = abs(loads.Vu)
    Mua = abs(loads.Mu)

    if vu_cap_demand is not None:
        Vu_cap = max(Vu, vu_cap_demand)
    else:
        Vu_cap = _capacity_shear(Vu, flex.Mn, Mua, R=R)
    concrete = concrete_shear(geo, mat, loads.Pu, hm_for_Vc)
    Vc = concrete["Vc_kg"]
    Vs = _Vs(geo, mat, reinf)
    Vn = Vc + Vs
    phi_Vn = C.PHI_SHEAR * Vn

    # 11.10.7 / 11.10.8: comparar con Vua (cortante de análisis), no con Vu_cap amplificado.
    threshold = C.SHEAR_COEF_1 * mat.sqrt_fc * geo.Acw
    vu_norm = vu_for_min_steel if vu_for_min_steel is not None else Vu_cap
    rho_h_min = 0.0025 if vu_norm >= threshold else 0.002

    if phi_Vn < Vu_cap:
        rho_new = _required_rho_h(geo, mat, Vu_cap, Vc, rho_h_min)
        reinf = Reinforcement(rho_h=rho_new, rho_v=reinf.rho_v, n_capas=reinf.n_capas)
        Vs = _Vs(geo, mat, reinf)
        Vn = Vc + Vs
        phi_Vn = C.PHI_SHEAR * Vn

    # 11.10.7/11.10.8: ρh adoptado debe ser al menos el mínimo normativo
    reinf = Reinforcement(
        rho_h=max(reinf.rho_h, rho_h_min),
        rho_v=minimum_reinforcement_check(
            geo, mat, WallLoads(loads.Pu, vu_norm, loads.Mu), rho_h=max(reinf.rho_h, rho_h_min), hm=hm_for_Vc
        )["rho_v_min"],
        n_capas=reinf.n_capas,
    )
    Vs = _Vs(geo, mat, reinf)
    Vn = Vc + Vs
    phi_Vn = C.PHI_SHEAR * Vn

    _tol = 1e-9
    ok = phi_Vn >= Vu_cap * (1.0 - _tol)  # tolerancia numérica para evitar falso NO CUMPLE
    vn_max = C.SHEAR_COEF_2 * mat.sqrt_fc * geo.Acw
    vn_ok = Vn <= vn_max * (1.0 + _tol)

    result = ShearResult(
        Vu_orig=Vu,
        Vu_cap=Vu_cap,
        Vc=Vc,
        Vs=Vs,
        Vn=Vn,
        phi_Vn=phi_Vn,
        ok=ok,
        vn_limit_ok=vn_ok,
        details={**concrete, "Vn_kg": Vn, "Vn_max_kg": vn_max, "phi": C.PHI_SHEAR,
                 "Vu_analysis_kg": Vu, "Vu_capacity_kg": Vu_cap, "fc_kg_cm2": mat.fc, "fyt_kg_cm2": mat.fyt},
    )
    return result, reinf
