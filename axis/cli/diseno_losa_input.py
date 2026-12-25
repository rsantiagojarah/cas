"""Diseno losa input: responsabilidad extraída del módulo handlers_diseno."""

from __future__ import annotations
from axis.core.exceptions import NoActiveProject, InvalidInput
from axis.core.project import get_active_project_path
from axis.core.database import read_csv, write_csv
from axis.core.utils import to_float
from axis.cli.tables import format_table
from axis.cli.handlers import get_base_path


def handle_losa_define(args: list[str]) -> str:
    """cas losa define <nombre> <fc> <fy> <b> <h> <rec>"""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    if len(args) < 5:
        raise InvalidInput("Uso: cas losa define [nombre] <fc> <fy> <b> <h> <rec>")
    if len(args) >= 6:
        nombre, fc, fy, b, h, rec = args[0], args[1], args[2], args[3], args[4], args[5]
    else:
        nombre, fc, fy, b, h, rec = "", args[0], args[1], args[2], args[3], args[4]
    row = {"nombre": nombre, "fc": fc, "fy": fy, "b": b, "h": h, "rec": rec}
    rows = read_csv(project_path, "losa")
    if rows and "nombre" not in rows[0]:
        rows = []
    idx = next((i for i, r in enumerate(rows) if r.get("nombre") == nombre), None)
    if idx is not None:
        rows[idx] = row
    else:
        rows.append(row)
    write_csv(project_path, rows, "losa")
    return f"Losa '{nombre or '(sin nombre)'}' definida: fc={fc}, fy={fy}, b={b}, h={h}, rec={rec}."


def handle_losa_list(args: list[str]) -> str:
    """cas losa list"""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    rows = read_csv(project_path, "losa")
    if not rows:
        return "No hay losas. Use: cas losa define [nombre] <fc> <fy> <b> <h> <rec>"
    for i, r in enumerate(rows):
        r["N"] = str(i + 1)
    cols = ["N", "nombre", "fc", "fy", "b", "h", "rec"] if "nombre" in rows[0] else ["N", "fc", "fy", "b", "h", "rec"]
    return "Losas\n\n" + format_table(rows, columns=cols)


def handle_losa_delete(args: list[str]) -> str:
    """cas losa delete <nombre|índice>"""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    if not args:
        raise InvalidInput("Uso: cas losa delete <nombre>  o  cas losa delete <índice>")
    ident = args[0]
    rows = read_csv(project_path, "losa")
    if not rows:
        raise InvalidInput("No hay losas.")
    try:
        idx = int(ident)
        if idx < 1 or idx > len(rows):
            raise InvalidInput(f"Índice {idx} inválido. Hay {len(rows)} losa(s). Use 'cas losa list'.")
        nombre_borrar = rows[idx - 1].get("nombre", "")
        pop_idx = idx - 1
    except ValueError:
        nombre_borrar = ident
        pop_idx = next((i for i, r in enumerate(rows) if r.get("nombre") == nombre_borrar), None)
        if pop_idx is None:
            raise InvalidInput(f"No hay losa con nombre '{nombre_borrar}'. Use 'cas losa list'.")
    rows.pop(pop_idx)
    write_csv(project_path, rows, "losa")
    momentos = read_csv(project_path, "losa_momentos")
    n_antes = len(momentos)
    if momentos and "losa" in momentos[0]:
        momentos = [m for m in momentos if m.get("losa", "") != nombre_borrar]
        write_csv(project_path, momentos, "losa_momentos")
    quitar_m = n_antes - len(momentos)
    cortantes = read_csv(project_path, "losa_cortante")
    n_c = len(cortantes)
    if cortantes and "losa" in cortantes[0]:
        cortantes = [c for c in cortantes if c.get("losa", "") != nombre_borrar]
        write_csv(project_path, cortantes, "losa_cortante")
    quitar_c = n_c - len(cortantes)
    msg = f"Losa '{nombre_borrar or ident}' eliminada."
    if quitar_m > 0 or quitar_c > 0:
        msg += f" {quitar_m} momento(s), {quitar_c} cortante(s) de esa losa también eliminados."
    return msg


def handle_losa_momento(args: list[str]) -> str:
    """cas losa momento add <nombre_losa> <nombre> <Mu>  |  list [losa]  |  delete <i>"""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    if not args:
        raise InvalidInput("Uso: cas losa momento add <nombre_losa> <nombre> <Mu>  |  list  |  delete <i>")
    sub = args[0].lower()
    if sub == "add":
        if len(args) < 3:
            raise InvalidInput("Uso: cas losa momento add [nombre_losa] <nombre> <Mu>  (nombre puede ser varias palabras)")
        if len(args) == 3:
            nombre_losa = (read_csv(project_path, "losa") or [{}])[0].get("nombre", "")
            nombre_mom = args[1]
            mu_val = args[2]
        else:
            nombre_losa = args[1]
            mu_val = args[-1]
            nombre_mom = " ".join(args[2:-1]).strip() or "—"
        try:
            to_float(mu_val)
        except (ValueError, TypeError):
            raise InvalidInput(f"Mu debe ser numérico: {mu_val}")
        rows = read_csv(project_path, "losa_momentos")
        nueva = {"losa": nombre_losa, "nombre": nombre_mom, "Mu": mu_val}
        idx = next((i for i, r in enumerate(rows) if r.get("losa", "") == nombre_losa and r.get("nombre", "") == nombre_mom), None)
        if idx is not None:
            rows[idx] = nueva
            msg = "Momento actualizado"
        else:
            rows.append(nueva)
            msg = "Momento añadido"
        write_csv(project_path, rows, "losa_momentos")
        return f"{msg} a '{nombre_losa}': '{nombre_mom}' Mu={mu_val}."
    if sub == "list":
        rows = read_csv(project_path, "losa_momentos")
        if not rows:
            return "No hay momentos. Use: cas losa momento add <nombre_losa> <nombre> <Mu>"
        filtro = args[1] if len(args) > 1 else None
        if filtro and "losa" in rows[0]:
            rows = [r for r in rows if r.get("losa") == filtro]
        if not rows:
            return f"No hay momentos para la losa '{filtro}'."
        for i, r in enumerate(rows):
            r["N"] = str(i + 1)
        cols = ["N", "losa", "nombre", "Mu"] if rows and "losa" in rows[0] else ["N", "nombre", "Mu"]
        return "Momentos\n\n" + format_table(rows, columns=cols)
    if sub == "delete":
        if len(args) < 2:
            raise InvalidInput("Uso: cas losa momento delete <indice>")
        try:
            idx = int(args[1])
        except ValueError:
            raise InvalidInput("El índice debe ser un número.")
        rows = read_csv(project_path, "losa_momentos")
        if idx < 1 or idx > len(rows):
            raise InvalidInput(f"Índice {idx} inválido. Hay {len(rows)} momento(s).")
        rows.pop(idx - 1)
        write_csv(project_path, rows, "losa_momentos")
        return f"Momento {idx} eliminado."
    raise InvalidInput("Uso: cas losa momento add <nombre_losa> <nombre> <Mu>  |  list  |  delete <i>")


def handle_losa_cortante(args: list[str]) -> str:
    """cas losa cortante add <nombre_losa> <nombre> <Vu>  |  list [losa]  |  delete <i>"""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    if not args:
        raise InvalidInput("Uso: cas losa cortante add <nombre_losa> <nombre> <Vu>  |  list  |  delete <i>")
    sub = args[0].lower()
    if sub == "add":
        if len(args) < 3:
            raise InvalidInput("Uso: cas losa cortante add [nombre_losa] <nombre> <Vu>")
        if len(args) == 3:
            nombre_losa = (read_csv(project_path, "losa") or [{}])[0].get("nombre", "")
            nombre_v = args[1]
            vu_val = args[2]
        else:
            nombre_losa = args[1]
            vu_val = args[-1]
            nombre_v = " ".join(args[2:-1]).strip() or "—"
        try:
            to_float(vu_val)
        except (ValueError, TypeError):
            raise InvalidInput(f"Vu debe ser numérico: {vu_val}")
        rows = read_csv(project_path, "losa_cortante")
        nueva = {"losa": nombre_losa, "nombre": nombre_v, "Vu": vu_val}
        idx = next((i for i, r in enumerate(rows) if r.get("losa", "") == nombre_losa and r.get("nombre", "") == nombre_v), None)
        if idx is not None:
            rows[idx] = nueva
            msg = "Cortante actualizado"
        else:
            rows.append(nueva)
            msg = "Cortante añadido"
        write_csv(project_path, rows, "losa_cortante")
        return f"{msg} a '{nombre_losa}': '{nombre_v}' Vu={vu_val}."
    if sub == "list":
        rows = read_csv(project_path, "losa_cortante")
        if not rows:
            return "No hay cortantes. Use: cas losa cortante add <nombre_losa> <nombre> <Vu>"
        filtro = args[1] if len(args) > 1 else None
        if filtro and "losa" in rows[0]:
            rows = [r for r in rows if r.get("losa") == filtro]
        if not rows:
            return f"No hay cortantes para la losa '{filtro}'."
        for i, r in enumerate(rows):
            r["N"] = str(i + 1)
        cols = ["N", "losa", "nombre", "Vu"] if rows and "losa" in rows[0] else ["N", "nombre", "Vu"]
        return "Cortantes\n\n" + format_table(rows, columns=cols)
    if sub == "delete":
        if len(args) < 2:
            raise InvalidInput("Uso: cas losa cortante delete <indice>")
        try:
            idx = int(args[1])
        except ValueError:
            raise InvalidInput("El índice debe ser un número.")
        rows = read_csv(project_path, "losa_cortante")
        if idx < 1 or idx > len(rows):
            raise InvalidInput(f"Índice {idx} inválido. Hay {len(rows)} cortante(s).")
        rows.pop(idx - 1)
        write_csv(project_path, rows, "losa_cortante")
        return f"Cortante {idx} eliminado."
    raise InvalidInput("Uso: cas losa cortante add <nombre_losa> <nombre> <Vu>  |  list  |  delete <i>")
