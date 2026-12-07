"""Operación registrada: diseño completo de muros RNE E.060.

Registro: ("diseno", "muro")
Entradas (data):
  - nombre, hm, lm, t, fc, fy, fyt, Pu, Vu, Mu  (obligatorios)
  - delta_u, c, Mn_manual, boundary_method, joint_Av, joint_mu, R (opcionales)
  Unidades internas: cm, kg, kg/cm², kg·cm
"""

from __future__ import annotations

from axis.core.registry import register
from axis.core.exceptions import InvalidInput
from axis.core.utils import to_float
from axis.muros.models import WallGeometry, WallMaterials, WallLoads, StoryData
from axis.muros.designer import design_wall, design_wall_multi_story
from axis.muros.serialization import _serialize, _serialize_multi


@register("diseno", "muro")
def diseno_muro(data: dict) -> dict:
    """Ejecuta el diseño completo de un muro y devuelve dict serializable."""
    required = ("nombre", "hm", "lm", "t", "fc", "fy", "fyt", "Pu", "Vu", "Mu")
    for key in required:
        if key not in data:
            raise InvalidInput(f"Falta el parámetro '{key}'.")

    nombre = str(data["nombre"])
    hm = to_float(data["hm"])
    lm = to_float(data["lm"])
    t = to_float(data["t"])
    fc = to_float(data["fc"])
    fy = to_float(data["fy"])
    fyt = to_float(data["fyt"])
    Pu = to_float(data["Pu"])
    Vu = to_float(data["Vu"])
    Mu = to_float(data["Mu"])

    delta_u = to_float(data.get("delta_u"), default=None) if "delta_u" in data else None
    c_val = to_float(data.get("c"), default=None) if "c" in data else None
    Mn_man = to_float(data.get("Mn_manual"), default=None) if "Mn_manual" in data else None
    b_method = data.get("boundary_method")
    j_Av = to_float(data.get("joint_Av"), default=None) if "joint_Av" in data else None
    j_mu = to_float(data.get("joint_mu"), default=1.0)
    R = to_float(data["R"]) if "R" in data else 6.0

    if hm <= 0 or lm <= 0 or t <= 0:
        raise InvalidInput("hm, lm, t deben ser positivos.")
    if fc <= 0 or fy <= 0 or fyt <= 0:
        raise InvalidInput("fc, fy, fyt deben ser positivos.")

    geo = WallGeometry(hm=hm, lm=lm, t=t)
    mat = WallMaterials(fc=fc, fy=fy, fyt=fyt)
    loads = WallLoads(Pu=Pu, Vu=Vu, Mu=Mu, delta_u=delta_u, c=c_val, Mn_manual=Mn_man)

    result = design_wall(
        nombre=nombre,
        geo=geo,
        mat=mat,
        loads=loads,
        boundary_method=b_method,
        joint_Av=j_Av,
        joint_mu=j_mu,
        R=R,
        vu_for_min_steel=abs(Vu),
    )

    return _serialize(result, R=R)


@register("diseno", "muro_multi")
def diseno_muro_multi(data: dict) -> dict:
    """Ejecuta el diseno multipiso completo de un muro."""
    for key in ("nombre", "lm", "t", "fc", "fy", "fyt", "pisos"):
        if key not in data:
            raise InvalidInput(f"Falta el parametro '{key}'.")

    nombre = str(data["nombre"])
    lm = to_float(data["lm"])
    t = to_float(data["t"])
    fc = to_float(data["fc"])
    fy = to_float(data["fy"])
    fyt = to_float(data["fyt"])

    mat = WallMaterials(fc=fc, fy=fy, fyt=fyt)

    pisos_raw = data["pisos"]
    if not pisos_raw:
        raise InvalidInput("Debe haber al menos un piso.")

    stories = []
    for p in pisos_raw:
        mn = to_float(p.get("Mn_manual"), default=None) if p.get("Mn_manual") else None
        c_v = to_float(p.get("c"), default=None) if p.get("c") else None
        vu_cap = to_float(p["Vu_cap"]) if "Vu_cap" in p else None
        vua_sx = to_float(p["Vua_sx_max_kg"]) if p.get("Vua_sx_max_kg") not in (None, "") else None
        nu_j = to_float(p["Nu_junta_kg"]) if p.get("Nu_junta_kg") not in (None, "") else None
        pcm_j = to_float(p["Pcm_junta_tn"]) if p.get("Pcm_junta_tn") not in (None, "") else None
        stories.append(
            StoryData(
                piso=int(p["piso"]),
                hm=to_float(p["hm"]),
                Pu=to_float(p["Pu"]),
                Vu=to_float(p["Vu"]),
                Mu=to_float(p["Mu"]),
                Mn_manual=mn,
                c=c_v,
                Vu_cap_demand=vu_cap,
                Vua_sx_max_kg=vua_sx,
                Nu_junta_kg=nu_j,
                Pcm_junta_tn=pcm_j,
            )
        )

    delta_u = to_float(data.get("delta_u"), default=None) if data.get("delta_u") else None
    b_method = data.get("boundary_method")
    j_Av = to_float(data.get("joint_Av"), default=None) if data.get("joint_Av") not in (None, "") else None
    j_mu = to_float(data.get("joint_mu"), default=1.0)
    k = to_float(data.get("k_buckling"), default=1.0)
    R = to_float(data.get("R"), default=6.0) if data.get("R") not in (None, "") else 6.0

    result = design_wall_multi_story(
        nombre=nombre,
        lm=lm,
        t=t,
        mat=mat,
        stories=stories,
        boundary_method=b_method,
        delta_u=delta_u,
        joint_Av=j_Av,
        joint_mu=j_mu,
        k_buckling=k,
        R=R,
    )

    return _serialize_multi(result, R=R)
