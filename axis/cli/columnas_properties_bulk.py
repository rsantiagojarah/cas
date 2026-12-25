"""Columnas properties bulk: responsabilidad extraída del módulo handlers_columnas."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.data.column_inputs import write_column_csv as write_csv
from axis.core.database import read_csv, ELEMENT_FIELDNAMES
from axis.cli.tables import format_table
from axis.cli.columnas_common import _project, _story_from_esfuerzos
from axis.cli.columnas_properties_parse import (
    _column_targets_from_esfuerzos,
    _is_numeric,
    _normalize_col_props_rows,
    _parse_col_props_values,
    _upsert_col_props_row,
)


def handle_columna_props_bulk(args: list[str]) -> str:
    """cas columna props-bulk: mismas propiedades para varias columnas."""
    pp = _project()
    if "--actualizar" in args:
        from axis.cli.columnas_properties_updates import update_command

        return update_command(pp, args)
    if not args:
        raise InvalidInput(
            "Uso habitual (varios grupos = un comando por grupo):\n"
            "  cas columna props-bulk <UN1> <UN2> ... <k> <lu> <Ix> <Iy> <Ag> <Bd> [fc] [fy]\n"
            "  cas columna props-bulk <UN1> <UN2> ... -- <k> <lu> ...\n"
            "\n"
            "Ejemplo — grupo A y grupo B con props distintas:\n"
            "  cas columna props-bulk 1 20 30 40 50 -- --dos-inercias 1.0 300 5e6 5e6 1600 0.5\n"
            "  cas columna props-bulk 5 4 8 9 -- --dos-inercias 1.2 280 4e6 4e6 1400 0.5\n"
            "\n"
            "Atajos opcionales (solo si quiere la MISMA props en muchas columnas sin listarlas):\n"
            "  --todas      -> todas las de col_esfuerzos\n"
            "  --faltantes  -> solo las que aun no tienen props\n"
            "\n"
            "  Una inercia: --una-inercia <k> <lu> <I> <Ag> <Bd> [fc fy]."
        )

    use_esfuerzos = False
    only_missing = False
    i = 0
    if args[0] == "--todas":
        use_esfuerzos = True
        i = 1
    elif args[0] == "--faltantes":
        use_esfuerzos = True
        only_missing = True
        i = 1

    rest = args[i:]
    if use_esfuerzos:
        prop_args = rest
    elif "--" in rest:
        sep = rest.index("--")
        un_tokens = [t.strip() for t in rest[:sep] if t.strip()]
        prop_args = rest[sep + 1 :]
    else:
        un_tokens = []
        prop_start = None
        for j, tok in enumerate(rest):
            if _is_numeric(tok):
                prop_start = j
                break
            un_tokens.append(tok.strip())
        if prop_start is None:
            raise InvalidInput("No se encontraron parametros numericos. Separe con '--' si lo prefiere.")
        prop_args = rest[prop_start:]

    values = _parse_col_props_values(prop_args)

    if use_esfuerzos:
        targets = _column_targets_from_esfuerzos(pp, only_missing=only_missing)
        if not targets:
            msg = (
                "No hay columnas pendientes en esfuerzos."
                if only_missing
                else ("No hay esfuerzos importados. Use 'cas columna etabs-import'.")
            )
            raise InvalidInput(msg)
    else:
        if not un_tokens:
            raise InvalidInput("Indique al menos un Unique_Name, o use --todas / --faltantes.")
        targets = []
        for un in un_tokens:
            if not un:
                continue
            targets.append((_story_from_esfuerzos(pp, un), un))

    existing = read_csv(pp, "col_props")
    fieldnames = ELEMENT_FIELDNAMES["col_props"]
    _normalize_col_props_rows(existing, fieldnames)

    n_new = 0
    n_upd = 0
    sin_story: list[str] = []
    for story, un in targets:
        accion = _upsert_col_props_row(pp, existing, fieldnames, story, un, values)
        if accion == "agregadas":
            n_new += 1
        else:
            n_upd += 1
        if not story:
            sin_story.append(un)

    write_csv(pp, existing, "col_props", fieldnames)

    for i_row, r in enumerate(existing):
        r["N"] = str(i_row + 1)
    cols = ["N", "Story", "Unique_Name", "k", "lu", "Ix", "Iy", "Ag", "Ec", "Bd"]
    msg = f"Props masivas: {len(targets)} columna(s) — " f"{n_new} agregada(s), {n_upd} actualizada(s)."
    if sin_story:
        msg += f"\n  Sin Story en esfuerzos ({len(sin_story)}): " + ", ".join(sin_story[:8]) + ("..." if len(sin_story) > 8 else "")
    return msg + "\n\n" + format_table(existing, columns=cols)
