"""Diseno viga input: responsabilidad extraída del módulo handlers_diseno."""

from __future__ import annotations
from axis.core.exceptions import NoActiveProject, InvalidInput
from axis.core.project import get_active_project_path
from axis.core.database import read_csv, write_csv
from axis.cli.tables import format_table
from axis.cli.handlers import get_base_path


def handle_viga_define(args: list[str]) -> str:
    """cas viga define [nombre] fc fy b h rec"""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    if len(args) < 5:
        raise InvalidInput("Uso: cas viga define [nombre] <fc> <fy> <b> <h> <rec>")
    if len(args) >= 6:
        nombre, fc, fy, b, h, rec = args[0], args[1], args[2], args[3], args[4], args[5]
    else:
        nombre, fc, fy, b, h, rec = "", args[0], args[1], args[2], args[3], args[4]
    row = {"nombre": nombre, "fc": fc, "fy": fy, "b": b, "h": h, "rec": rec}
    rows = read_csv(project_path, "viga")
    if rows and "nombre" not in rows[0]:
        rows = []
    idx = next((i for i, r in enumerate(rows) if r.get("nombre") == nombre), None)
    if idx is not None:
        rows[idx] = row
    else:
        rows.append(row)
    write_csv(project_path, rows, "viga")
    return f"Viga '{nombre or '(sin nombre)'}' definida: fc={fc}, fy={fy}, b={b}, h={h}, rec={rec}."


def handle_viga_list(args: list[str]) -> str:
    """cas viga list"""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    rows = read_csv(project_path, "viga")
    if not rows:
        return "No hay vigas. Use: cas viga define [nombre] <fc> <fy> <b> <h> <rec>"
    for i, r in enumerate(rows):
        r["N"] = str(i + 1)
    cols = ["N", "nombre", "fc", "fy", "b", "h", "rec"] if "nombre" in rows[0] else ["N", "fc", "fy", "b", "h", "rec"]
    return "Vigas\n\n" + format_table(rows, columns=cols)


def handle_viga_delete(args: list[str]) -> str:
    """cas viga delete <nombre|índice>"""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    if not args:
        raise InvalidInput("Uso: cas viga delete <nombre>  o  cas viga delete <índice>")
    ident = args[0]
    rows = read_csv(project_path, "viga")
    if not rows:
        raise InvalidInput("No hay vigas.")
    try:
        idx = int(ident)
        if idx < 1 or idx > len(rows):
            raise InvalidInput(f"Índice {idx} inválido. Hay {len(rows)} viga(s). Use 'cas viga list'.")
        nombre_borrar = rows[idx - 1].get("nombre", "")
        pop_idx = idx - 1
    except ValueError:
        nombre_borrar = ident
        pop_idx = next((i for i, r in enumerate(rows) if r.get("nombre") == nombre_borrar), None)
        if pop_idx is None:
            raise InvalidInput(f"No hay viga con nombre '{nombre_borrar}'. Use 'cas viga list'.")
    rows.pop(pop_idx)
    write_csv(project_path, rows, "viga")
    momentos = read_csv(project_path, "viga_momentos")
    n_antes = len(momentos)
    if momentos and "viga" in momentos[0]:
        momentos = [m for m in momentos if m.get("viga", "") != nombre_borrar]
        write_csv(project_path, momentos, "viga_momentos")
    quitar_m = n_antes - len(momentos)
    cortantes = read_csv(project_path, "viga_cortante")
    n_c = len(cortantes)
    if cortantes and "viga" in cortantes[0]:
        cortantes = [c for c in cortantes if c.get("viga", "") != nombre_borrar]
        write_csv(project_path, cortantes, "viga_cortante")
    quitar_c = n_c - len(cortantes)
    msg = f"Viga '{nombre_borrar or ident}' eliminada."
    if quitar_m > 0 or quitar_c > 0:
        msg += f" {quitar_m} momento(s), {quitar_c} cortante(s) de esa viga también eliminados."
    return msg
