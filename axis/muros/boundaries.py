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
from axis.muros.flexure import _c_approx


def stress_boundary_required(compression, limit_on, limit_off, previous=False):
    if compression > limit_on:
        return True
    if compression < limit_off:
        return False
    return previous


def boundary_deformation(
    geo: WallGeometry,
    mat: WallMaterials,
    loads: WallLoads,
    reinf: Reinforcement,
) -> BoundaryResult:
    """Elementos de borde por deformación (Art. 21.9.7.4).

    C_lim = lm / [600 · (δu / H_total)]
    Requiere borde si c_base ≥ C_lim
    """
    delta_u = loads.delta_u
    if delta_u is None or delta_u <= 0:
        return BoundaryResult(requires=False, method="DEFORMACION", details={"nota": "δu no proporcionado", "evaluated": False})

    H = geo.hm
    if H <= 0:
        return BoundaryResult(requires=False, method="DEFORMACION", details={"nota": "hm inválido", "evaluated": False})

    # Cociente de deriva δu/H, limitado inferiormente a DEFORM_RATIO_MIN
    ratio = delta_u / H
    ratio_eff = max(ratio, C.DEFORM_RATIO_MIN)
    denom = C.DEFORM_DENOM * ratio_eff
    C_lim = geo.lm / denom if denom > 0 else geo.lm * 1000.0

    if loads.c is None:
        return BoundaryResult(False, "DEFORMACION", {"evaluated": False, "nota": "Falta c por compatibilidad."})
    c_base = loads.c
    requires = c_base >= C_lim

    Mua = abs(loads.Mu)
    Vu = abs(loads.Vu)
    L_ext = None
    if requires:
        term_m = Mua / (4.0 * Vu) if Vu > 0 else geo.lm
        L_ext = max(geo.lm, term_m)

    largo_borde = None
    if requires and c_base > 0:
        largo_borde = max(c_base / 2.0, c_base - 0.10 * geo.lm)

    return BoundaryResult(
        requires=requires,
        method="DEFORMACION",
        details={
            "c_base": round(c_base, 2),
            "C_lim": round(C_lim, 2),
            "delta_u": delta_u,
            "H_total": H,
            "ratio_du_H": round(ratio, 6),
            "ratio_min_ok": ratio >= C.DEFORM_RATIO_MIN,
            "L_ext": round(L_ext, 2) if L_ext else None,
            "largo_borde": round(largo_borde, 2) if largo_borde else None,
        },
    )


def boundary_stress(
    geo: WallGeometry,
    mat: WallMaterials,
    loads: WallLoads,
) -> BoundaryResult:
    """Elementos de borde por esfuerzos (Art. 21.9.7.5).

    σ_max = Pu/Ag + Mu·y/Ig
    Requiere borde si σ > 0.20 f'c
    No requiere si σ < 0.15 f'c
    """
    Ag = geo.Acw
    if Ag <= 0:
        return BoundaryResult(requires=False, method="ESFUERZO", details={"nota": "Ag inválido"})

    stress_axial = -loads.Pu / Ag
    y = geo.lm / 2.0
    Ig = geo.Ig
    stress_flex = abs(loads.Mu) * y / Ig if Ig > 0 else 0.0

    sigma_max = max(0.0, stress_axial + stress_flex, stress_axial - stress_flex)

    limit_on = C.STRESS_ON * mat.fc
    limit_off = C.STRESS_OFF * mat.fc

    requires = stress_boundary_required(sigma_max, limit_on, limit_off)

    largo_borde = None
    if requires:
        c_base = loads.c
        if c_base is not None and c_base > 0:
            largo_borde = max(c_base / 2.0, c_base - 0.10 * geo.lm)

    return BoundaryResult(
        requires=requires,
        method="ESFUERZO",
        details={
            "sigma_max": round(sigma_max, 2),
            "evaluated": not requires or loads.c is not None,
            "limit_ON": round(limit_on, 2),
            "limit_OFF": round(limit_off, 2),
            "largo_borde": round(largo_borde, 2) if largo_borde else None,
        },
    )


def design_boundary(
    geo: WallGeometry,
    mat: WallMaterials,
    loads: WallLoads,
    reinf: Reinforcement,
    method: Optional[str] = None,
) -> BoundaryResult:
    """Selecciona método de elementos de borde.

    Si method es None, auto-detecta: DEFORMACION si hay δu, sino ESFUERZO.
    """
    if method is None:
        method = "DEFORMACION" if (loads.delta_u is not None and loads.delta_u > 0) else "ESFUERZO"

    if method not in ("DEFORMACION", "ESFUERZO"):
        raise InvalidInput("Método de borde no reconocido.")
    if method == "DEFORMACION":
        return boundary_deformation(geo, mat, loads, reinf)
    return boundary_stress(geo, mat, loads)
