"""Conservación de demandas aun cuando no se pueda iniciar su verificación."""

from axis.application.plate_inputs import transform_force
from axis.muros.plate_webs import check


def pending_demand(force, axes, reason="Verificación pendiente de los datos y referencias."):
    try:
        display = transform_force(force, axes, require_confirmation=False)
        reference = "confirmed" if axes.get("confirmed") is True else "provisional"
    except (ValueError, KeyError, TypeError):
        display, reference = dict(force), "etabs_unmapped"
    return {
        "raw_force": dict(force),
        "display_force": display,
        "display_reference": reference,
        "axes": dict(axes),
        "state": "SIN VERIFICAR",
        "checks": [check("Datos y correspondencia", None, note=reason)],
    }
