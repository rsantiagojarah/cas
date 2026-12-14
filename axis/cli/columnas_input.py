"""Columnas input: responsabilidad extraída del módulo handlers_columnas."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.data.column_inputs import write_column_csv as write_csv
from axis.core.database import read_csv, ELEMENT_FIELDNAMES
from axis.cli.tables import format_table
from axis.cli.columnas_common import _esfuerzos_station_0, _project


def handle_columna_esfuerzos(args: list[str]) -> str:
    """cas columna esfuerzos <Story> <Unique_Name> <Station> <Output_Case> <Step_Type> <P> <M2> <M3>"""
    pp = _project()
    if len(args) not in (8, 10, 11):
        raise InvalidInput(
            "Uso: cas columna esfuerzos <Story> <Unique_Name> <Station> "
            "<Output_Case> <Step_Type> <P> <M2> <M3> [V2 V3 T]\n"
            "  P en Tn, M2/M3 en Tn-m. Step_Type: Max/Min o '-' si no aplica."
        )
    try:
        story = args[0]
        un = args[1]
        station = args[2]
        oc = args[3]
        st = args[4] if args[4] != "-" else ""
        P = float(args[5])
        M2 = float(args[6])
        M3 = float(args[7])
    except ValueError:
        raise InvalidInput("P, M2 y M3 deben ser numericos.")

    row = {
        "Story": story,
        "Unique_Name": un,
        "Station": station,
        "Output_Case": oc,
        "Step_Type": st,
        "P": P,
        "M2": M2,
        "M3": M3,
    }
    if len(args) >= 10:
        row.update(V2=args[8], V3=args[9])
    if len(args) == 11:
        row["T"] = args[10]

    existing = read_csv(pp, "col_esfuerzos")
    existing.append(row)

    write_csv(pp, existing, "col_esfuerzos", ELEMENT_FIELDNAMES["col_esfuerzos"])
    return f"Esfuerzo agregado ({un}, {oc}). Total: {len(existing)} registros."


def handle_columna_esfuerzos_list(args: list[str]) -> str:
    """cas columna esfuerzos-list [Unique_Name] -> Listar esfuerzos (solo Station 0)."""
    pp = _project()
    rows = read_csv(pp, "col_esfuerzos")
    if not rows:
        return "No hay esfuerzos de columnas."
    nombre = args[0] if args else None
    if nombre:
        rows = [r for r in rows if r.get("Unique_Name") == nombre]
        if not rows:
            raise InvalidInput(f"Sin esfuerzos para '{nombre}'.")
    for i, r in enumerate(rows):
        r["N"] = str(i + 1)
    cols = ["N", "Story", "Unique_Name", "Station", "Output_Case", "Step_Type", "P", "M2", "M3"]
    return "Esfuerzos de columnas\n\n" + format_table(rows, columns=cols)


def handle_columna_story_forces(args: list[str]) -> str:
    """cas columna story-forces <Story> <Output_Case> <P> <VX> <VY>"""
    pp = _project()
    if len(args) < 5:
        raise InvalidInput("Uso: cas columna story-forces <Story> <Output_Case> <P> <VX> <VY>\n" "  P, VX, VY en Tn.")
    try:
        story = args[0]
        oc = args[1]
        P = float(args[2])
        VX = float(args[3])
        VY = float(args[4])
    except ValueError:
        raise InvalidInput("P, VX y VY deben ser numericos.")

    row = {"Story": story, "Output_Case": oc, "P": P, "VX": VX, "VY": VY}
    existing = read_csv(pp, "col_story_forces")
    existing.append(row)

    write_csv(pp, existing, "col_story_forces", ELEMENT_FIELDNAMES["col_story_forces"])

    for i, r in enumerate(existing):
        r["N"] = str(i + 1)
    cols = ["N", "Story", "Output_Case", "P", "VX", "VY"]
    return f"Story force agregada. Total: {len(existing)}\n\n" + format_table(existing, columns=cols)


def handle_columna_drifts(args: list[str]) -> str:
    """cas columna drifts <Story> <Output_Case> <Drift>"""
    pp = _project()
    if len(args) < 3:
        raise InvalidInput("Uso: cas columna drifts <Story> <Output_Case> <Drift>")
    try:
        story = args[0]
        oc = args[1]
        drift = float(args[2])
    except ValueError:
        raise InvalidInput("Drift debe ser numerico.")

    row = {"Story": story, "Output_Case": oc, "Drift": drift}
    existing = read_csv(pp, "col_drifts")
    existing.append(row)

    write_csv(pp, existing, "col_drifts", ELEMENT_FIELDNAMES["col_drifts"])

    for i, r in enumerate(existing):
        r["N"] = str(i + 1)
    return f"Drift agregado. Total: {len(existing)}\n\n" + format_table(existing, columns=["N", "Story", "Output_Case", "Drift"])


def handle_columna_alturas(args: list[str]) -> str:
    """cas columna alturas <Story> <Height>"""
    pp = _project()
    if len(args) < 2:
        raise InvalidInput("Uso: cas columna alturas <Story> <Height(m)>")
    try:
        story = args[0]
        height = float(args[1])
    except ValueError:
        raise InvalidInput("Height debe ser numerico.")

    row = {"Story": story, "Height": height}
    existing = read_csv(pp, "col_alturas")
    idx = next((i for i, r in enumerate(existing) if r.get("Story") == story), None)
    if idx is not None:
        existing[idx] = row
        msg = f"Altura de '{story}' actualizada."
    else:
        existing.append(row)
        msg = f"Altura de '{story}' agregada."

    write_csv(pp, existing, "col_alturas", ELEMENT_FIELDNAMES["col_alturas"])

    for i, r in enumerate(existing):
        r["N"] = str(i + 1)
    return msg + "\n\n" + format_table(existing, columns=["N", "Story", "Height"])


def handle_columna_factor_r(args: list[str]) -> str:
    """cas columna factor-r <R_X> <R_Y>"""
    pp = _project()
    if len(args) < 2:
        raise InvalidInput("Uso: cas columna factor-r <R_X> <R_Y>")
    try:
        r_x = float(args[0])
        r_y = float(args[1])
    except ValueError:
        raise InvalidInput("R_X y R_Y deben ser numericos.")

    row = {"R_X": r_x, "R_Y": r_y}
    write_csv(pp, [row], "col_factor_r", ELEMENT_FIELDNAMES["col_factor_r"])
    return f"Factor R configurado: R_X={r_x}, R_Y={r_y}"
