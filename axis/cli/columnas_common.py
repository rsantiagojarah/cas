"""Columnas common: responsabilidad extraída del módulo handlers_columnas."""

from __future__ import annotations
from pathlib import Path
from axis.core.exceptions import NoActiveProject
from axis.core.project import get_active_project_path
from axis.core.database import read_csv
from axis.cli.tables import COLUMNAS_HEADER_MAP
from axis.cli.handlers import get_base_path

_DELTA_HEADER_MAP = {**COLUMNAS_HEADER_MAP, "Pu": "Pu\n(kg)"}


PROCEDIMIENTO_COLUMNAS_E060 = """PROCEDIMIENTO DE DISEÑO DE COLUMNAS E.060

FASE 0 - Preparacion
  1. Importar o registrar: esfuerzos de columnas, Story Forces, Story Drifts y alturas.
  2. Definir propiedades: k, lu, Ix, Iy, Ag, Bd, fc y fy.
  3. Cargar diagramas P-M y asignarlos a cada columna.

FASE 1 - Estabilidad global por piso
  Paso 1: calcular indice Q y clasificar cada piso/direccion como arriostrado o no arriostrado.

FASE 2 - Esbeltez y segundo orden
  Paso 2: obtener M1/M2 en las stations extremas.
  Paso 3: decidir si se pueden ignorar efectos de segundo orden.
  Paso 4: calcular Cm.
  Paso 5: calcular delta con EI, Pc y Pu.

FASE 3 - Demandas amplificadas
  Paso 6: amplificar M2 y M3 en Station 0.

FASE 4 - Capacidad y verificacion
  Paso 7: obtener Mn2/Mn3 desde los diagramas P-M.
  Paso 8: ordenar estados sismicos combinados.
  Paso 9: verificar P-M y generar resumen.

Atajos utiles:
  cas columna etabs-import [R_X] [R_Y]  -> trae datos desde ETABS.
  cas columna diseno                    -> ejecuta las fases 1 a 4 con datos ya preparados.
  cas columna etabs-diseno [R_X] [R_Y]  -> importa y diseña en un solo comando.
"""


def _project() -> Path:
    p = get_active_project_path(get_base_path())
    if not p:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    return p


def _col_results_dir(pp: Path) -> Path:
    d = pp / "results" / "columnas"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _to_f(val, default=None):
    if val is None or str(val).strip() in ("", "None"):
        return default
    return float(str(val).replace(",", "."))


def _is_station_0(station) -> bool:
    """True si Station es 0 (solo trabajamos con Station 0 en columnas)."""
    if station is None:
        return False
    s = str(station).strip()
    if s == "0":
        return True
    try:
        return float(s) == 0.0
    except ValueError:
        return False


def _esfuerzos_station_0(esfuerzos: list[dict]) -> list[dict]:
    """Filtra esfuerzos dejando solo los que tienen Station 0."""
    return [r for r in esfuerzos if _is_station_0(r.get("Station"))]


def _story_from_esfuerzos(pp: Path, unique_name: str) -> str:
    """Obtiene Story del primer registro en col_esfuerzos (Station 0) para ese Unique_Name."""
    esfuerzos = _esfuerzos_station_0(read_csv(pp, "col_esfuerzos"))
    for r in esfuerzos:
        if str(r.get("Unique_Name", "")).strip() == str(unique_name).strip():
            return str(r.get("Story", "")).strip()
    return ""
