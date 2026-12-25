"""Transformación explícita entre referencias locales: P conserva el signo ETABS."""
from axis.interaction import transform_demand  # Contrato histórico y cálculo compartido.


def assignment_transform(assignment):
    confirmed = str(assignment.get("EjesConfirmados", "")).lower() in ("true", "si", "sí", "1")
    if not confirmed:
        raise ValueError("Falta confirmar ejes y origen del diagrama: use muro asignar ... EJES giro d2_m d3_m.")
    return {
        "rotation_deg": float(assignment.get("Giro", 0)),
        "d2_m": float(assignment.get("Origen2", 0)),
        "d3_m": float(assignment.get("Origen3", 0)),
    }
