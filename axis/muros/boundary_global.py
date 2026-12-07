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


def _boundary_deformation_global(
    lm: float,
    t: float,
    H_total: float,
    mat: WallMaterials,
    delta_u: float,
    c_base: float,
    Mua_base: float,
    Vu_base: float,
    height_2_floors: float,
    Pu_base_kg: float = 0.0,
) -> BoundaryResult:
    """Elementos de borde DEFORMACION global (Art. 21.9.7.4)."""
    if delta_u <= 0 or H_total <= 0:
        return BoundaryResult(requires=False, method="DEFORMACION", details={"nota": "delta_u o H_total invalido", "evaluated": False})

    # Cociente de deriva global δu/H_total, limitado inferiormente a DEFORM_RATIO_MIN
    ratio = delta_u / H_total
    ratio_eff = max(ratio, C.DEFORM_RATIO_MIN)
    denom = C.DEFORM_DENOM * ratio_eff
    C_lim = lm / denom if denom > 0 else lm * 1000.0
    requires = c_base >= C_lim

    L_ext = None
    largo_borde = None
    if requires:
        term_m = Mua_base / (4.0 * Vu_base) if Vu_base > 0 else lm
        L_ext = max(lm, term_m, height_2_floors)
        if c_base > 0:
            largo_borde = max(c_base / 2.0, c_base - 0.10 * lm)

    # Pu en Tn y deformación en acero de borde (εs ≈ 0.003*(lm - c)/c)
    Pu_tn = round(Pu_base_kg / 1000.0, 2) if Pu_base_kg else 0.0
    epsilon_s = round(0.003 * (lm - c_base) / c_base, 4) if c_base > 0 and c_base < lm else None

    return BoundaryResult(
        requires=requires,
        method="DEFORMACION",
        details={
            "c_base": round(c_base, 2),
            "C_lim": round(C_lim, 2),
            "delta_u": delta_u,
            "H_total": H_total,
            "ratio_du_H": round(ratio, 6),
            "ratio_min_ok": ratio >= C.DEFORM_RATIO_MIN,
            "L_ext": round(L_ext, 2) if L_ext else None,
            "z_end": round(min(H_total, L_ext), 2) if L_ext else None,
            "largo_borde": round(largo_borde, 2) if largo_borde else None,
            "Pu_tn": Pu_tn,
            "epsilon_s": epsilon_s,
        },
    )


def _boundary_stress_global(
    lm: float,
    t: float,
    H_total: float,
    mat: WallMaterials,
    stories_sorted: list[StoryData],
) -> BoundaryResult:
    """Elementos de borde ESFUERZO global (Art. 21.9.7.5)."""
    Ag = lm * t
    Ig = t * lm**3 / 12.0
    y = lm / 2.0
    limit_on = C.STRESS_ON * mat.fc
    limit_off = C.STRESS_OFF * mat.fc

    stress_report = []
    z_current = 0.0
    prev_state = False
    segments = []
    seg_start = None

    for story in stories_sorted:
        s_axial = -story.Pu / Ag if Ag > 0 else 0.0
        s_flex = abs(story.Mu) * y / Ig if Ig > 0 else 0.0
        sigma_max = max(0.0, s_axial + s_flex, s_axial - s_flex)

        if sigma_max > limit_on:
            state_on = True
        elif sigma_max < limit_off:
            state_on = False
        else:
            state_on = prev_state

        stress_report.append(
            {
                "piso": story.piso,
                "z": round(z_current, 2),
                "sigma_max": round(sigma_max, 2),
                "estado": "ON" if state_on else "OFF",
            }
        )

        if state_on and seg_start is None:
            seg_start = z_current
        elif not state_on and seg_start is not None:
            segments.append((seg_start, z_current))
            seg_start = None

        prev_state = state_on
        z_current += story.hm

    if seg_start is not None:
        segments.append((seg_start, H_total))

    requires = len(segments) > 0
    return BoundaryResult(
        requires=requires,
        method="ESFUERZO",
        details={
            "stress_report": stress_report,
            "segments": segments,
            "limit_ON": round(limit_on, 2),
            "limit_OFF": round(limit_off, 2),
        },
    )
