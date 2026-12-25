"""Table format: responsabilidad extraída del módulo tables."""

from __future__ import annotations
from tabulate import tabulate
from axis.presentation.colors import colorize_table
from axis.presentation.beam_headers import CORTANTE_HEADER_MAP, FLEXION_HEADER_MAP, VIGAS_HEADER_MAP
from axis.presentation.column_headers import COLUMNAS_HEADER_MAP
from axis.presentation.wall_headers import MUROS_HEADER_MAP


def _cell_str(val: object, decimal_places: int | None = None) -> str:
    if val is None or (isinstance(val, str) and val.lower() == "none"):
        return "-"
    if val == "-" or (isinstance(val, str) and val.strip() == "-"):
        return "-"
    if val is True or (isinstance(val, str) and val.lower() == "true"):
        return "Si"
    if val is False or (isinstance(val, str) and val.lower() == "false"):
        return "No"
    if decimal_places is not None:
        try:
            f = float(val)
            return f"{f:.{decimal_places}f}"
        except (TypeError, ValueError):
            pass
    return str(val)


def format_table(
    rows: list[dict],
    columns: list[str] | None = None,
    header_map: dict[str, str] | None = None,
    decimal_places: int | None = None,
) -> str:
    """Formatea filas en tabla minimalista, centrada. DRY: un solo lugar para tablas."""
    if not rows:
        return "(sin datos)"
    cols = columns or list(rows[0].keys())
    m = header_map or {}
    headers = [
        m.get(c)
        or VIGAS_HEADER_MAP.get(c)
        or FLEXION_HEADER_MAP.get(c)
        or CORTANTE_HEADER_MAP.get(c)
        or MUROS_HEADER_MAP.get(c)
        or COLUMNAS_HEADER_MAP.get(c)
        or c
        for c in cols
    ]
    table_rows = [[_cell_str(row.get(c, ""), decimal_places) for c in cols] for row in rows]
    n = len(headers)
    raw = tabulate(
        table_rows,
        headers=headers,
        tablefmt="grid",
        colalign=("center",) * n,
    )
    return colorize_table(raw)
