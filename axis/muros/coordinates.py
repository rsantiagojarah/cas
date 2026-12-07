"""Transformación explícita entre referencias locales: P conserva el signo ETABS."""

import math


def transform_demand(p, m2, m3, rotation_deg=0.0, d2_m=0.0, d3_m=0.0):
    """Momentos en tf·m; nuevo origen menos origen ETABS, expresado en sus ejes 2/3.

    Primero M'=M-r×F: M2'=M2-d3*P, M3'=M3+d2*P.
    Luego se expresan en una base 2/3 girada rotation_deg alrededor del eje 1.
    No hay valores absolutos, reflejos ni inversión automática del eje axial.
    """
    values = (p, m2, m3, rotation_deg, d2_m, d3_m)
    if not all(math.isfinite(v) for v in values):
        raise ValueError("La demanda y la transformación deben ser finitas.")
    m2, m3 = m2 - d3_m * p, m3 + d2_m * p
    angle = math.radians(rotation_deg)
    c, s = math.cos(angle), math.sin(angle)
    return p, c * m2 + s * m3, -s * m2 + c * m3


def assignment_transform(assignment):
    confirmed = str(assignment.get("EjesConfirmados", "")).lower() in ("true", "si", "sí", "1")
    if not confirmed:
        raise ValueError("Falta confirmar ejes y origen del diagrama: use muro asignar ... EJES giro d2_m d3_m.")
    return {
        "rotation_deg": float(assignment.get("Giro", 0)),
        "d2_m": float(assignment.get("Origen2", 0)),
        "d3_m": float(assignment.get("Origen3", 0)),
    }
