"""Irregular context: responsabilidad extraída del módulo handlers_irregular."""

from __future__ import annotations
from dataclasses import dataclass
from contextvars import ContextVar
from pathlib import Path
from types import ModuleType
from axis.core.exceptions import InvalidInput, NoActiveProject
from axis.core.project import get_active_project_path
from axis.cli.handlers import get_base_path
from axis.cli.colors import ok, fail
from axis.sismico import irregularidades_verificacion as _verif_legacy
from axis.sismico import irregularidades_verificacion_2026 as _verif_2026
from axis.sismico.irregularidades_persistencia import DEFAULT_STORE, STORE_2026


def _parse_float(s: str, nombre: str) -> float:
    try:
        return float(s.replace(",", "."))
    except ValueError:
        raise InvalidInput(f"{nombre} debe ser un numero. Recibido: {s}")


def _salida_verificacion(existe: bool) -> str:
    """existe=True -> hay irregularidad; existe=False -> no hay."""
    return fail("Existe") if existe else ok("No existe")


@dataclass(frozen=True)
class IrregularConfig:
    norma_label: str
    cmd_prefix: str
    store_file: str
    verif: ModuleType
    tabla_altura: str
    tabla_planta: str


CFG_LEGACY = IrregularConfig(
    norma_label="E.030",
    cmd_prefix="cas irregular",
    store_file=DEFAULT_STORE,
    verif=_verif_legacy,
    tabla_altura="Tabla 8",
    tabla_planta="Tabla 9",
)


CFG_2026 = IrregularConfig(
    norma_label="E.030 2026",
    cmd_prefix="cas irregular 2026",
    store_file=STORE_2026,
    verif=_verif_2026,
    tabla_altura="Tabla 11",
    tabla_planta="Tabla 12",
)


_config: ContextVar[IrregularConfig] = ContextVar("irregular_config", default=CFG_LEGACY)


def _current_config() -> IrregularConfig:
    return _config.get()


def _V() -> ModuleType:
    return _current_config().verif


def _store() -> str:
    return _current_config().store_file


def _cmd() -> str:
    return _current_config().cmd_prefix


def _diafragma_criterio_txt() -> str:
    if _current_config() is CFG_2026:
        return "Criterio 1: abertura > 50% area bruta. " "Criterio 2: seccion neta < 50% area bruta equivalente.\n"
    return "Criterio 1: abertura > 50% area bruta. Criterio 2: seccion neta < 25% seccion total.\n"


def _extraer_sentido(args: list[str]) -> tuple[str, list[str]]:
    """Si args[0] es X o Y, retorna (sentido, resto). Si no, lanza."""
    if not args:
        raise InvalidInput(f"Indique sentido X o Y. Ej: {_cmd()} rigidez X 500 800 750")
    s = args[0].upper()
    if s not in ("X", "Y"):
        raise InvalidInput("Primer argumento debe ser X o Y (sentido de analisis).")
    return s, args[1:]


def _get_project_path() -> Path:
    path = get_active_project_path(get_base_path())
    if not path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    return Path(path)
