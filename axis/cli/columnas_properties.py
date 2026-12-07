"""Columnas properties: responsabilidad extraída del módulo handlers_columnas."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.core.database import read_csv, write_csv, ELEMENT_FIELDNAMES
from axis.cli.tables import format_table
from axis.cli.columnas_common import _project, _story_from_esfuerzos
from axis.cli.columnas_properties_parse import _ec_from_fc, _is_numeric, _normalize_col_props_rows


def handle_columna_props(args: list[str]) -> str:
    """cas columna props <Unique_Name> <k> <lu> <Ix> <Iy> <Ag> <Bd> [fc] [fy]
    Ec se calcula segun E.060: Ec = 15000*sqrt(fc). Default fc=210 kg/cm2.
    Story desde esfuerzos (etabs-import). Forma antigua: <Story> <Unique_Name> ...
    Si solo se pasa una inercia (6 numeros tras UN), se usa Ix=Iy.
    """
    pp = _project()
    if len(args) < 6:
        raise InvalidInput(
            "Uso: cas columna props <Unique_Name> <k> <lu> <Ix> <Iy> <Ag> <Bd> [fc] [fy]\n"
            "  Ec = 15000*sqrt(fc) (E.060). fc por defecto 210 kg/cm2.\n"
            "  k, lu: cm; Ix/Iy: cm4; Ag: cm2; Bd: adimensional.\n"
            "  Una sola inercia: <UN> <k> <lu> <I> <Ag> <Bd> [fc] [fy]."
        )
    try:
        # Forma con Story explícito: Story, UN, k, lu, ...
        if len(args) >= 8 and not _is_numeric(args[1]) and _is_numeric(args[2]):
            story = args[0]
            un = args[1]
            k = float(args[2])
            lu = float(args[3])
            if len(args) >= 10:
                # Story, UN, k, lu, Ix, Iy, Ag, Bd, fc, [fy]
                Ix = float(args[4])
                Iy = float(args[5])
                Ag = float(args[6])
                Bd = float(args[7])
                fc = float(args[8]) if len(args) > 8 else 210.0
                fy = float(args[9]) if len(args) > 9 else 4200.0
            elif len(args) >= 9:
                # Story, UN, k, lu, Ix, Iy, Ag, Bd, fc
                Ix = float(args[4])
                Iy = float(args[5])
                Ag = float(args[6])
                Bd = float(args[7])
                fc = float(args[8])
                fy = float(args[9]) if len(args) > 9 else 4200.0
            elif len(args) == 8:
                # Story, UN, k, lu, Ix, Iy, Ag, Bd (fc=210)
                Ix = float(args[4])
                Iy = float(args[5])
                Ag = float(args[6])
                Bd = float(args[7])
                fc = 210.0
                fy = 4200.0
            else:
                # 7 args: Story, UN, k, lu, I, Ag, Bd
                I_val = float(args[4])
                Ix = I_val
                Iy = I_val
                Ag = float(args[5])
                Bd = float(args[6])
                fc = 210.0
                fy = 4200.0
            Ec = _ec_from_fc(fc)
        else:
            # Forma sin Story: UN, k, lu, ...
            un = args[0]
            story = _story_from_esfuerzos(pp, un)
            if len(args) >= 9:
                # UN, k, lu, Ix, Iy, Ag, Bd, fc, [fy]
                k = float(args[1])
                lu = float(args[2])
                Ix = float(args[3])
                Iy = float(args[4])
                Ag = float(args[5])
                Bd = float(args[6])
                fc = float(args[7]) if len(args) > 7 else 210.0
                fy = float(args[8]) if len(args) > 8 else 4200.0
            elif len(args) >= 8:
                # UN, k, lu, Ix, Iy, Ag, Bd, [fc]
                k = float(args[1])
                lu = float(args[2])
                Ix = float(args[3])
                Iy = float(args[4])
                Ag = float(args[5])
                Bd = float(args[6])
                fc = float(args[7]) if len(args) > 7 else 210.0
                fy = float(args[8]) if len(args) > 8 else 4200.0
            elif len(args) >= 7:
                # UN, k, lu, I, Ag, Bd, fc (una inercia)
                k = float(args[1])
                lu = float(args[2])
                I_val = float(args[3])
                Ix = I_val
                Iy = I_val
                Ag = float(args[4])
                Bd = float(args[5])
                fc = float(args[6]) if len(args) > 6 else 210.0
                fy = float(args[7]) if len(args) > 7 else 4200.0
            else:
                # 6 args: UN, k, lu, I, Ag, Bd
                k = float(args[1])
                lu = float(args[2])
                I_val = float(args[3])
                Ix = I_val
                Iy = I_val
                Ag = float(args[4])
                Bd = float(args[5])
                fc = 210.0
                fy = 4200.0
            Ec = _ec_from_fc(fc)
    except ValueError:
        raise InvalidInput("Parametros numericos invalidos.")

    row = {
        "Story": story,
        "Unique_Name": un,
        "k": k,
        "lu": lu,
        "Ix": Ix,
        "Iy": Iy,
        "Ag": Ag,
        "Ec": Ec,
        "Bd": Bd,
        "fc": fc,
        "fy": fy,
    }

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
    cols = ["N", "Story", "Unique_Name", "k", "lu", "Ix", "Iy", "Ag", "Ec", "Bd"]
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
    cols = ["N", "Story", "Unique_Name", "k", "lu", "Ix", "Iy", "Ag", "Ec", "Bd", "fc", "fy"]
    return "Propiedades de columnas\n\n" + format_table(rows, columns=cols)
