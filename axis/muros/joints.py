"""Corte por fricción: la tracción axial no aporta compresión de contacto."""

import math
from axis.core.exceptions import InvalidInput
from axis.muros.constants import RNE as C
from axis.muros.models import JointResult


def verify_joint(geo, mat, loads, Vu_demand, Av, mu=1.0, Nu_kg=None):
    if not math.isfinite(mu) or mu <= 0 or not math.isfinite(Av) or Av < 0:
        raise InvalidInput("mu debe ser positivo y Av no negativo; ambos finitos.")
    if Nu_kg is not None and (not math.isfinite(Nu_kg) or Nu_kg < 0):
        raise InvalidInput("Nu de contacto debe ser una compresión no negativa.")
    compression = Nu_kg if Nu_kg is not None else max(0.0, -loads.Pu)
    # El acero primero debe resistir la tracción neta que abre la junta.
    tension = max(loads.Pu, 0.0)
    available_steel = max(0.0, Av * mat.fy - tension / C.PHI_JOINT_FRICTION)
    friction = mu * (compression + available_steel)
    limit_fc, limit_area = C.JOINT_COEF_1 * mat.fc * geo.Acw, C.JOINT_COEF_2 * geo.Acw
    vn = min(friction, limit_fc, limit_area)
    capacity = C.PHI_JOINT_FRICTION * vn
    tension_ok = C.PHI_JOINT_FRICTION * Av * mat.fy >= tension * (1 - 1e-9)
    details = dict(compression_contact_kg=compression, tension_kg=tension, available_steel_force_kg=available_steel,
                   friction_kg=friction, limit_fc_kg=limit_fc, limit_area_kg=limit_area, phi=C.PHI_JOINT_FRICTION,
                   Vu_kg=abs(Vu_demand), tension_ok=tension_ok)
    return JointResult(vn, capacity, tension_ok and capacity >= abs(Vu_demand) * (1 - 1e-9), Av, mu, details)


def design_joint(geo, mat, loads, demand, reinf, Av=None, mu=1.0, Nu_kg=None):
    provided = Av is not None
    area = Av if provided else reinf.rho_v * geo.Acw
    result = verify_joint(geo, mat, loads, demand, area, mu, Nu_kg)
    if not result.ok and not provided:
        compression = Nu_kg if Nu_kg is not None else max(0.0, -loads.Pu)
        tension = max(loads.Pu, 0) / C.PHI_JOINT_FRICTION
        required = (abs(demand) / (C.PHI_JOINT_FRICTION * mu) - compression + tension) / mat.fy
        area = max(area, required)
        result = verify_joint(geo, mat, loads, demand, area, mu, Nu_kg)
        reinf.rho_v = max(reinf.rho_v, area / geo.Acw)
    return result
