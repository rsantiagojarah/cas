"""Sismo context 2026: responsabilidad extraída del módulo sismo_handlers_2026."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.core.project import get_active_project_path
import re


def _get_project_path():
    from axis.cli.handlers import get_base_path

    path = get_active_project_path(get_base_path())
    if not path:
        raise InvalidInput("No hay proyecto activo. Use 'cas use <proyecto>'.")
    return path


R0_VALIDOS = (8, 7, 6, 5, 4, 3.5, 3)


MATERIAL_MAP = {
    "concreto": "concreto_armado",
    "acero": "acero",
    "albañileria": "albanileria",
    "albanileria": "albanileria",
    "madera": "madera",
    "emdl": "emdl",
    "ductilidad_limitada": "emdl",
    "concreto_ductilidad_limitada": "emdl",
}


_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
