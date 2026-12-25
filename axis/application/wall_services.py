"""Servicios sustituibles del flujo de muros; fábrica sin consultas al modelo."""

from pathlib import Path
from axis.core.contracts import WallSources
from axis.core.exceptions import NoActiveProject
from axis.core.project import get_active_project_path


def active_project():
    project = get_active_project_path(Path.cwd())
    if project is None:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    return project


def default_wall_sources():
    from axis.data.wall_source import EtabsWallSource

    source = EtabsWallSource()
    return WallSources(active_project, source.forces, source.stories, source.contacts, source.reset)
