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
from axis.muros.checks import compression_capacity
from axis.muros.boundary_global import _boundary_deformation_global, _boundary_stress_global


def design_wall_multi_story(
    nombre: str,
    lm: float,
    t: float,
    mat: WallMaterials,
    stories: list[StoryData],
    boundary_method: Optional[str] = None,
    delta_u: Optional[float] = None,
    joint_Av: Optional[float] = None,
    joint_mu: float = 1.0,
    k_buckling: float = 1.0,
    R: float | None = None,
) -> MultiStoryResult:
    """Diseño multipiso de un muro según RNE E.060.

    Para cada piso: flexion, agrietamiento, corte (sin borde individual).
    Luego calcula elementos de borde globalmente con H_total.
    """
    from axis.muros.single_story import design_wall

    if not stories or len({s.piso for s in stories}) != len(stories):
        raise InvalidInput("Se requieren pisos distintos y no vacíos.")
    sorted_stories = sorted(stories, key=lambda s: s.piso)
    H_total = sum(s.hm for s in sorted_stories)

    story_results: list[StoryDesignResult] = []

    for story in sorted_stories:
        geo = WallGeometry(hm=story.hm, lm=lm, t=t)
        loads = WallLoads(
            Pu=story.Pu,
            Vu=story.Vu,
            Mu=story.Mu,
            Mn_manual=story.Mn_manual,
            c=story.c,
        )
        # hm desde este nivel hasta el tope (para αc en Vc; coherente con TABLA 4A)
        hm_desde_nivel_hasta_tope = sum(s.hm for s in sorted_stories if s.piso >= story.piso)
        vu_min_steel = story.Vua_sx_max_kg if story.Vua_sx_max_kg is not None else abs(story.Vu)
        result = design_wall(
            nombre=f"{nombre}_P{story.piso}",
            geo=geo,
            mat=mat,
            loads=loads,
            boundary_method="ESFUERZO",
            joint_Av=joint_Av,
            joint_mu=joint_mu,
            R=R,
            vu_cap_demand=story.Vu_cap_demand,
            hm_for_Vc=hm_desde_nivel_hasta_tope,
            vu_for_min_steel=vu_min_steel,
            nu_junta_kg=story.Nu_junta_kg,
        )
        result.compression_phi_Pn = compression_capacity(geo, mat, k_buckling)
        if abs(story.Mu) < 1e-9 and story.Pu < 0:
            result.compression_ok = -story.Pu <= result.compression_phi_Pn
        story_results.append(
            StoryDesignResult(
                piso=story.piso,
                result=result,
                vua_sx_max_kg=story.Vua_sx_max_kg,
                nu_junta_kg=story.Nu_junta_kg,
                pcm_junta_tn=story.Pcm_junta_tn,
            )
        )

    # Auto-detectar metodo de borde
    if boundary_method is None:
        boundary_method = "DEFORMACION" if delta_u is not None else "ESFUERZO"
    if boundary_method not in ("DEFORMACION", "ESFUERZO"):
        raise InvalidInput("Método de borde no reconocido.")
    if boundary_method == "DEFORMACION" and delta_u is None:
        boundary_global = BoundaryResult(False, "DEFORMACION", {"evaluated": False, "nota": "Falta delta_u."})
        return MultiStoryResult(nombre, lm, t, H_total, story_results, boundary_global, delta_u, k_buckling)

    # Calcular borde globalmente
    base_story = sorted_stories[0]
    boundary_global = None

    if boundary_method == "DEFORMACION" and delta_u is not None:
        c_base = base_story.c
        if c_base is None:
            boundary_global = BoundaryResult(False, "DEFORMACION", {"evaluated": False, "nota": "Falta c en la base."})
            return MultiStoryResult(nombre, lm, t, H_total, story_results, boundary_global, delta_u, k_buckling)

        height_2 = sum(s.hm for s in sorted_stories[:2]) if len(sorted_stories) >= 2 else sorted_stories[0].hm

        boundary_global = _boundary_deformation_global(
            lm,
            t,
            H_total,
            mat,
            delta_u,
            c_base,
            abs(base_story.Mu),
            abs(base_story.Vu),
            height_2,
            Pu_base_kg=base_story.Pu,
        )

        z_end = boundary_global.details.get("z_end")
        largo = boundary_global.details.get("largo_borde")
        z_acc = 0.0
        for sr in story_results:
            st = next(s for s in sorted_stories if s.piso == sr.piso)
            z_start = z_acc
            z_acc += st.hm
            req = False
            if boundary_global.requires and z_end is not None:
                if z_start < z_end and z_acc > 0:
                    req = True
            sr.requires_boundary = req
            sr.largo_borde = largo if req else None
            sr.boundary_height = st.hm if req else None
            sr.result.boundary = BoundaryResult(
                req,
                "DEFORMACION",
                {
                    "evaluated": boundary_global.details.get("evaluated", True),
                    "c_base": c_base,
                    "largo_borde": largo if req else None,
                },
            )

    elif boundary_method == "ESFUERZO":
        boundary_global = _boundary_stress_global(lm, t, H_total, mat, sorted_stories)

        segs = boundary_global.details.get("segments", [])
        z_acc = 0.0
        for sr in story_results:
            st = next(s for s in sorted_stories if s.piso == sr.piso)
            z_start = z_acc
            z_end_story = z_acc + st.hm
            z_acc = z_end_story
            req = False
            for seg_s, seg_e in segs:
                if seg_s < z_end_story and seg_e > z_start:
                    req = True
                    break
            sr.requires_boundary = req
            sr.largo_borde = max(st.c / 2, st.c - 0.1 * lm) if req and st.c is not None else None
            sr.boundary_height = st.hm if req else None
            if req and st.c is None:
                boundary_global.details["evaluated"] = False
                boundary_global.details["nota"] = "Falta c para dimensionar bordes."

    # Compresion pura
    geo_total = WallGeometry(hm=base_story.hm, lm=lm, t=t)
    phi_Pn = compression_capacity(geo_total, mat, k_buckling)

    return MultiStoryResult(
        nombre=nombre,
        lm=lm,
        t=t,
        H_total=H_total,
        stories=story_results,
        boundary_global=boundary_global,
        delta_u=delta_u,
        k_buckling=k_buckling,
        compression_phi_Pn=phi_Pn,
    )
