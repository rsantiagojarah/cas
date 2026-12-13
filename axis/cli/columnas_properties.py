"""Columnas properties: responsabilidad extraída del módulo handlers_columnas."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.data.column_inputs import write_column_csv as write_csv
from axis.core.database import read_csv, ELEMENT_FIELDNAMES
from axis.cli.tables import format_table
from axis.cli.columnas_common import _project, _story_from_esfuerzos
from axis.cli.columnas_properties_parse import _ec_from_fc, _is_numeric, _normalize_col_props_rows


def handle_columna_props(args: list[str]) -> str:
    """cas columna props <Unique_Name> <k> <lu> <Ix> <Iy> <Ag> <Bd> [fc] [fy]
    Ec se calcula segun E.060: Ec = 15000*sqrt(fc). Default fc=210 kg/cm2.
    Story desde esfuerzos (etabs-import). Forma antigua: <Story> <Unique_Name> ...
    Indique --una-inercia o --dos-inercias cuando los argumentos sean ambiguos.
    """
    pp = _project()
    if "--actualizar" in args:
        from axis.cli.columnas_properties_updates import update_command

        return update_command(pp, args)
    if len(args) < 6:
        raise InvalidInput(
            "Uso: cas columna props <Unique_Name> <k> <lu> <Ix> <Iy> <Ag> <Bd> [fc] [fy]\n"
            "  Ec = 15000*sqrt(fc) (E.060). fc por defecto 210 kg/cm2.\n"
            "  k, lu: cm; Ix/Iy: cm4; Ag: cm2; Bd: adimensional.\n"
            "  Una sola inercia: <UN> <k> <lu> <I> <Ag> <Bd> [fc] [fy]."
        )
    from axis.cli.columnas_properties_values import parse_values

    values_args = list(args)
    explicit_story = None
    if "--story" in values_args:
        index = values_args.index("--story")
        if index + 1 >= len(values_args):
            raise InvalidInput("--story requiere el nombre exacto del piso.")
        explicit_story = values_args[index + 1]
        del values_args[index:index + 2]
    if len(values_args) > 2 and not _is_numeric(values_args[1]) and not values_args[1].startswith("--"):
        story, un = values_args[:2]
        property_args = values_args[2:]
    else:
        un = values_args[0]
        story = explicit_story if explicit_story is not None else _story_from_esfuerzos(pp, un)
        property_args = values_args[1:]
    row = {"Story": story, "Unique_Name": un, **parse_values(property_args)}

    existing = read_csv(pp, "col_props")
    fieldnames = ELEMENT_FIELDNAMES["col_props"]
    _normalize_col_props_rows(existing, fieldnames)
    idx = next((i for i, r in enumerate(existing) if r.get("Unique_Name") == un and r.get("Story") == story), None)
    row_clean = {k: row.get(k) for k in fieldnames}
    if idx is not None:
        existing[idx] = row_clean
        msg = f"Propiedades de '{un}' (Story={story or '(sin story)'}) actualizadas."
    else:
        existing.append(row_clean)
        msg = f"Propiedades de '{un}' (Story={story or '(sin story)'}) agregadas."
    if not story:
        msg += " (Story no hallado en esfuerzos; importe con etabs-import o agregue esfuerzos primero.)"

    write_csv(pp, existing, "col_props", fieldnames)

    for i, r in enumerate(existing):
        r["N"] = str(i + 1)
    cols = property_columns(existing)
    return msg + "\n\n" + format_table(existing, columns=cols)


def handle_columna_props_remove(args: list[str]) -> str:
    """cas columna props-remove <Unique_Name> -> Borra las propiedades de esa columna."""
    pp = _project()
    if not args:
        raise InvalidInput("Uso: cas columna props-remove <Unique_Name>")
    un = args[0].strip()
    existing = read_csv(pp, "col_props")
    fieldnames = ELEMENT_FIELDNAMES["col_props"]
    _normalize_col_props_rows(existing, fieldnames)
    new_rows = [r for r in existing if str(r.get("Unique_Name", "")).strip() != un]
    if len(new_rows) == len(existing):
        raise InvalidInput(f"No hay propiedades para la columna '{un}'.")
    write_csv(pp, new_rows, "col_props", fieldnames)
    return f"Propiedades de la columna '{un}' eliminadas."


def handle_columna_props_list(args: list[str]) -> str:
    """cas columna props-list -> Listar propiedades."""
    pp = _project()
    rows = read_csv(pp, "col_props")
    if not rows:
        return "No hay propiedades de columnas. Use 'cas columna props ...'."
    for i, r in enumerate(rows):
        r["N"] = str(i + 1)
    cols = property_columns(rows)
    return "Propiedades de columnas\n\n" + format_table(rows, columns=cols)


def property_columns(rows):
    directional = any(str(row.get(name) or "").strip() for row in rows for name in ("k2", "k3", "lu2", "lu3"))
    fields = ["k", "lu", "k2", "k3", "lu2", "lu3"] if directional else ["k", "lu"]
    mode = ["Bd_Mode"] if any(row.get("Bd_Mode") for row in rows) else []
    depths = ["h2", "h3", "Depth_Source"] if any(row.get("h2") or row.get("h3") for row in rows) else []
    return ["N", "Story", "Unique_Name", *fields, "Ix", "Iy", "Ag", "Ec", "Bd", *mode, "fc", "fy", *depths, "Estado", "Motivo"]
