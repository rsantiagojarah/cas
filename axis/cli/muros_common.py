"""Utilidades compartidas de comandos de muros."""

from __future__ import annotations
from pathlib import Path

import re

from axis.core.exceptions import NoActiveProject

from axis.core.project import get_active_project_path


from axis.cli.handlers import get_base_path

try:
    import pandas as pd
except ImportError:
    pd = None

_MUROS_FIELDS = [
    "nombre",
    "hm",
    "lm",
    "t",
    "fc",
    "fy",
    "fyt",
    "Pu",
    "Vu",
    "Mu",
    "delta_u",
    "c",
    "Mn_manual",
]

_DEF_FIELDS = ["nombre", "lm", "t", "fc", "fy", "fyt"]

_PISOS_FIELDS = ["muro", "piso", "Story", "hm", "Pu", "Vu", "Mu", "Mn_manual", "c", "Combinacion", "Location"]


def _project() -> Path:
    p = get_active_project_path(get_base_path())
    if not p:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    return p


def _muros_results_dir(project_path: Path) -> Path:
    d = project_path / "results" / "muros_nucleo"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _sanitize(name: str) -> str:
    name = name.strip()
    return "".join(c for c in name if c.isalnum() or c in ("-", "_")) or "muro"


def _strip_ansi(text: str) -> str:
    """Elimina secuencias ANSI de color/formato del texto."""
    if not text:
        return text
    return re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", text)


def _to_f(val, default=None):
    """Convierte a float o devuelve default si vacío."""
    if val is None or val == "" or str(val).strip() == "":
        return default
    return float(str(val).replace(",", "."))
