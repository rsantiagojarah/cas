"""Columnas etabs import: responsabilidad extraída del módulo handlers_columnas."""

from __future__ import annotations

try:
    import pandas as pd
except ImportError:
    pd = None
from axis.core.exceptions import InvalidInput
from axis.core.database import write_csv, ELEMENT_FIELDNAMES
from axis.data.etabs_table_reader import clear_table_cache
from axis.cli.columnas_common import _project
from axis.cli.columnas_etabs_source import _etabs_column_forces, _etabs_story_definitions, _etabs_story_drifts, _etabs_story_forces


def handle_columna_etabs_import(args: list[str]) -> str:
    """cas columna etabs-import [R_X] [R_Y]

    Importa desde ETABS:
    - Element Forces - Columns -> esfuerzos de columnas
    - Story Forces (Location=Bottom) -> story forces
    - Story Drifts (SPX, SPY) -> drifts
    - Story Definitions -> alturas de entrepiso
    - Factor R (por defecto 8, 8)

    Requiere ETABS abierto con modelo cargado y análisis ejecutado.
    """
    pp = _project()
    if pd is None:
        raise InvalidInput("Se requiere pandas para importar desde ETABS: pip install pandas")
    clear_table_cache()
    r_x = 8.0
    r_y = 8.0
    if len(args) >= 2:
        try:
            r_x = float(args[0])
            r_y = float(args[1])
        except ValueError:
            pass
    lines: list[str] = []
    n_esf = 0
    n_sf = 0
    n_drift = 0
    n_alt = 0
    try:
        esfuerzos, _ = _etabs_column_forces()
        # Guardar todas las stations para Paso 2 (esbeltez) y Cm; Paso 6 usa solo Station 0
        n_esf = len(esfuerzos)
        write_csv(pp, esfuerzos, "col_esfuerzos", ELEMENT_FIELDNAMES["col_esfuerzos"])
        lines.append(f"  Esfuerzos de columnas: {n_esf} registros")
    except Exception as e:
        lines.append(f"  Esfuerzos de columnas: Error - {e}")
    try:
        sf = _etabs_story_forces()
        n_sf = len(sf)
        write_csv(pp, sf, "col_story_forces", ELEMENT_FIELDNAMES["col_story_forces"])
        lines.append(f"  Story Forces: {n_sf} registros")
    except Exception as e:
        lines.append(f"  Story Forces: Error - {e}")
    try:
        dr = _etabs_story_drifts()
        n_drift = len(dr)
        write_csv(pp, dr, "col_drifts", ELEMENT_FIELDNAMES["col_drifts"])
        lines.append(f"  Story Drifts: {n_drift} registros")
    except Exception as e:
        lines.append(f"  Story Drifts: Error - {e}")
    try:
        alt = _etabs_story_definitions()
        n_alt = len(alt)
        write_csv(pp, alt, "col_alturas", ELEMENT_FIELDNAMES["col_alturas"])
        lines.append(f"  Alturas de entrepiso: {n_alt} pisos")
    except Exception as e:
        lines.append(f"  Alturas: Error - {e}")
    write_csv(pp, [{"R_X": r_x, "R_Y": r_y}], "col_factor_r", ELEMENT_FIELDNAMES["col_factor_r"])
    lines.append(f"  Factor R: R_X={r_x}, R_Y={r_y}")
    header = "Importacion desde ETABS\n\n" + "\n".join(lines)
    header += "\n\nSiguiente: defina propiedades por columna (cas columna props ...)"
    header += "\nLuego cargue/asigne diagramas P-M y ejecute: cas columna diseno"
    return header
