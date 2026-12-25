"""Serialización única de resultados de muros; unidades internas originales."""

from __future__ import annotations
from axis.muros.status import story_status, design_status


def _serialize_multi(r, R: float | None = None) -> dict:
    """Convierte MultiStoryResult a dict."""
    pisos = []
    for sr in r.stories:
        s = _serialize(sr.result)
        s["piso"] = sr.piso
        s["borde_requiere_piso"] = sr.requires_boundary
        s["largo_borde"] = sr.largo_borde
        if sr.vua_sx_max_kg is not None:
            s["Vua_sx_max_kg"] = sr.vua_sx_max_kg
        if sr.nu_junta_kg is not None:
            s["Nu_junta_kg"] = sr.nu_junta_kg
        if sr.pcm_junta_tn is not None:
            s["Pcm_junta_tn"] = sr.pcm_junta_tn
        pisos.append(s)
    bg = r.boundary_global
    out = {
        "nombre": r.nombre,
        "lm": r.lm,
        "t": r.t,
        "H_total": r.H_total,
        "pisos": pisos,
        "borde_global_requiere": bg.requires if bg else None,
        "borde_global_metodo": bg.method if bg else None,
        "borde_global_detalle": bg.details if bg else None,
        "delta_u": r.delta_u,
        "k_buckling": r.k_buckling,
        "phi_Pn_compresion": r.compression_phi_Pn if r.compression_phi_Pn else None,
        "diseno_ok": r.ok,
        "R": R if R is not None else 6.0,
    }
    out["estado_diseno"] = design_status(out)
    return out


def _serialize(r, R: float | None = None) -> dict:
    """Convierte WallDesignResult a dict plano para almacenamiento/tabla."""
    f = r.flexure
    s = r.shear
    rf = r.reinforcement
    b = r.boundary
    j = r.joint
    out = {
        "nombre": r.nombre,
        "geometry_ok": r.geometry_ok,
        "phi_Pn_compresion": r.compression_phi_Pn,
        "compresion_ok": r.compression_ok,
        "thickness_msg": r.thickness_msg,
        "Mn": f.Mn,
        "Mua": f.Mua,
        "phi_Mn": f.Mn * f.phi,
        "flexion_ok": f.ok,
        "flexion_evaluada": f.evaluated,
        "flexion_fuente": f.source,
        "phi_flexion": f.phi,
        "Mcr": f.Mcr if f.Mcr is not None else None,
        "cracking_ok": f.cracking_ok,
        "Vu_orig": s.Vu_orig,
        "Vu_cap": s.Vu_cap,
        "Vc": s.Vc,
        "Vs": s.Vs,
        "Vn": s.Vn,
        "phi_Vn": s.phi_Vn,
        "corte_ok": s.ok,
        "vn_limit_ok": s.vn_limit_ok,
        "rho_h": rf.rho_h,
        "rho_v": rf.rho_v,
        "borde_requiere": b.requires if b else None,
        "borde_metodo": b.method if b else None,
        "borde_detalle": str(b.details) if b else None,
        "borde_evaluado": b.details.get("evaluated", True) if b else False,
        "junta_ok": j.ok if j else None,
        "Vn_joint": j.Vn_joint if j else None,
        "phi_Vn_joint": j.phi_Vn_joint if j else None,
        "Av_joint": j.Av if j else None,
        "mu_joint": j.mu if j else None,
        "diseno_ok": r.ok,
        "R": R if R is not None else 6.0,
    }
    out["estado_diseno"] = story_status(out)
    return out
