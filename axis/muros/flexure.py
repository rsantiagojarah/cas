"""Capacidad suministrada: no inventa posiciones de barras a partir de una cuantía."""

from axis.core.exceptions import InvalidInput
from axis.muros.constants import RNE as C
from axis.muros.models import FlexureResult


def design_flexure(geo, mat, loads, reinf):
    phi = C.PHI_COMPRESSION if loads.Pu < 0 else C.PHI_FLEX
    if loads.Mn_manual is None:
        return FlexureResult(0.0, abs(loads.Mu), False, phi=phi, evaluated=False, source="pendiente_diagrama_o_Mn")
    mn = loads.Mn_manual
    return FlexureResult(mn, abs(loads.Mu), phi * mn >= abs(loads.Mu), phi=phi, source="Mn_manual")


def _c_approx(geo, mat, loads, reinf):
    """Contrato antiguo: c debe proceder de compatibilidad o del usuario, nunca de |P|."""
    if loads.c is None:
        raise InvalidInput("Falta c de compatibilidad de deformaciones; no se estima con una cuantía preliminar.")
    return loads.c
