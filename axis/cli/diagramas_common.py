"""Entrada y almacenamiento compartidos de diagramas."""

from __future__ import annotations

from pathlib import Path

from axis.core.exceptions import NoActiveProject

from axis.core.project import get_active_project_path


from axis.cli.handlers import get_base_path

DIAGRAMAS_JSON = "diagramas.json"


def _project() -> Path:
    p = get_active_project_path(get_base_path())
    if not p:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    return p


def _sanitize(name: str) -> str:
    s = name.strip()
    return "".join(c for c in s if c.isalnum() or c in ("-", "_")) or "muro"
