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
    available_steel = max(0.0, Av * mat.fy - max(loads.Pu, 0.0))
    vn = min(mu * (compression + available_steel), C.JOINT_COEF_1 * mat.fc * geo.Acw, C.JOINT_COEF_2 * geo.Acw)
    capacity = C.PHI_JOINT_FRICTION * vn
    return JointResult(vn, capacity, capacity >= abs(Vu_demand) * (1 - 1e-9), Av, mu)


def design_joint(geo, mat, loads, demand, reinf, Av=None, mu=1.0, Nu_kg=None):
    provided = Av is not None
    area = Av if provided else reinf.rho_v * geo.Acw
    result = verify_joint(geo, mat, loads, demand, area, mu, Nu_kg)
    if not result.ok and not provided:
        compression = Nu_kg if Nu_kg is not None else max(0.0, -loads.Pu)
        required = (abs(demand) / (C.PHI_JOINT_FRICTION * mu) - compression + max(loads.Pu, 0)) / mat.fy
        area = max(area, required)
        result = verify_joint(geo, mat, loads, demand, area, mu, Nu_kg)
        reinf.rho_v = max(reinf.rho_v, area / geo.Acw)
    return result
