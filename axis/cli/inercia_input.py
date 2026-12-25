"""Inercia input: responsabilidad extraída del módulo handlers_inercia."""

from __future__ import annotations
from axis.core.exceptions import NoActiveProject, InvalidInput
from axis.core.project import get_active_project_path
from axis.core.database import read_csv, write_csv
from axis.core.utils import to_float
from axis.cli.tables import format_table
from axis.cli.handlers import get_base_path
from axis.operations.inercia_fisurada_calculos import CASOS_IE, n_from_fc, ig_bruta_cm4, mcr_tnm, CM4_A_M4


def _datos_ie_desde_elemento(elem: dict) -> dict:
    """Obtiene b, d, d_prima, n, Ig_m4, Mcr desde elemento (b, h, d, d_prima, fc)."""
    b = to_float(elem.get("b"))
    h = to_float(elem.get("h"))
    d = to_float(elem.get("d"))
    d_prima = to_float(elem.get("d_prima"))
    fc = to_float(elem.get("fc"))
    ig_cm4 = ig_bruta_cm4(b, h)
    ig_m4 = ig_cm4 * CM4_A_M4
    n = n_from_fc(fc)
    mcr = mcr_tnm(fc, b, h)
    return {"b": b, "d": d, "d_prima": d_prima, "n": n, "ig_m4": ig_m4, "mcr": mcr}


def handle_ie_define(args: list[str]) -> str:
    """cas inercia define <nombre> <caso> <b> <h> <d> <d'> <fc>"""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    if len(args) < 7:
        raise InvalidInput(
            "Uso: cas inercia define <nombre> <caso> <b> <h> <d> <d'> <fc>\n" "  b,h,d,d' cm; fc kg/cm². Se calculan Ig, Ec, n, Mcr."
        )
    nombre, caso = args[0].strip(), args[1].strip().lower()
    if caso not in CASOS_IE:
        raise InvalidInput(f"Caso no válido: {caso}. Use: {list(CASOS_IE)}")
    b, h, d, d_prima, fc = to_float(args[2]), to_float(args[3]), to_float(args[4]), to_float(args[5]), to_float(args[6])
    rows = read_csv(project_path, "ie_elementos")
    idx = next((i for i, r in enumerate(rows) if r.get("nombre") == nombre), None)
    row = {"nombre": nombre, "caso": caso, "b": b, "h": h, "d": d, "d_prima": d_prima, "fc": fc}
    if idx is not None:
        rows[idx] = row
    else:
        rows.append(row)
    write_csv(project_path, rows, "ie_elementos")
    secciones = ", ".join(CASOS_IE[caso]["secciones"])
    return f"Elemento '{nombre}' definido: caso={caso}, b={b}, h={h}, d={d}, d'={d_prima}, fc={fc}. Secciones: {secciones}."


def handle_ie_list(args: list[str]) -> str:
    """cas inercia list"""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    rows = read_csv(project_path, "ie_elementos")
    if not rows:
        return "No hay elementos. Use: cas inercia define <nombre> <caso> <b> <h> <d> <d'> <fc>"
    for i, r in enumerate(rows):
        r["N"] = str(i + 1)
    return "Elementos Ie\n\n" + format_table(rows, columns=["N", "nombre", "caso", "b", "h", "d", "d_prima", "fc"])


def handle_ie_delete(args: list[str]) -> str:
    """cas inercia delete <nombre>"""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    if not args:
        raise InvalidInput("Uso: cas inercia delete <nombre>")
    nombre = args[0]
    rows = read_csv(project_path, "ie_elementos")
    idx = next((i for i, r in enumerate(rows) if r.get("nombre") == nombre), None)
    if idx is None:
        raise InvalidInput(f"No existe elemento '{nombre}'. Use: cas inercia list.")
    rows.pop(idx)
    write_csv(project_path, rows, "ie_elementos")
    secs = read_csv(project_path, "ie_secciones")
    n_antes = len(secs)
    secs = [s for s in secs if s.get("elemento") != nombre]
    write_csv(project_path, secs, "ie_secciones")
    quitar = n_antes - len(secs)
    msg = f"Elemento '{nombre}' eliminado."
    if quitar > 0:
        msg += f" {quitar} sección(es) eliminada(s)."
    return msg


def handle_ie_seccion(args: list[str]) -> str:
    """cas inercia seccion add <elemento> <seccion> <As> <As'> <Ma> | list | delete <i>"""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    if not args:
        raise InvalidInput("Uso: cas inercia seccion add <elemento> <seccion> <As> <As'> <Ma> | list | delete <i>")
    sub = args[0].lower()
    if sub == "add":
        if len(args) < 6:
            raise InvalidInput(
                "Uso: cas inercia seccion add <elemento> <seccion> <As> <As'> <Ma>\n"
                "  As=acero en tracción, As'=en compresión. Apoyos: As=arriba; centro: As=abajo."
            )
        elemento, seccion = args[1], args[2]
        elementos = read_csv(project_path, "ie_elementos")
        elem = next((e for e in elementos if e.get("nombre") == elemento), None)
        if not elem:
            raise InvalidInput(f"No existe elemento '{elemento}'. Use: cas inercia define <nombre> <caso> <b> <h> <d> <d'> <fc>")
        if not all(elem.get(k) for k in ("b", "h", "d", "d_prima", "fc")):
            raise InvalidInput(
                f"Elemento '{elemento}' sin b,h,d,d',fc. Redefina con: cas inercia define <nombre> <caso> <b> <h> <d> <d'> <fc>"
            )
        caso = elem.get("caso", "")
        if caso not in CASOS_IE or seccion not in CASOS_IE[caso]["secciones"]:
            raise InvalidInput(f"Sección debe ser una de: {CASOS_IE.get(caso, {}).get('secciones', [])}")
        as_t, as_c, ma = to_float(args[3]), to_float(args[4], 0), to_float(args[5])
        rows = read_csv(project_path, "ie_secciones")
        nueva = {"elemento": elemento, "seccion": seccion, "as_traccion": as_t, "as_compresion": as_c, "Ma": ma}
        idx = next((i for i, r in enumerate(rows) if r.get("elemento") == elemento and r.get("seccion") == seccion), None)
        if idx is not None:
            rows[idx] = nueva
            msg = "Sección actualizada"
        else:
            rows.append(nueva)
            msg = "Sección añadida"
        write_csv(project_path, rows, "ie_secciones")
        return f"{msg}: '{elemento}' / {seccion}."
    if sub == "list":
        rows = read_csv(project_path, "ie_secciones")
        elementos = read_csv(project_path, "ie_elementos")
        filtro = args[1] if len(args) > 1 else None
        if filtro:
            rows = [r for r in rows if r.get("elemento") == filtro]
        if not rows:
            return "No hay secciones. Use: cas inercia seccion add <elemento> <seccion> <As> <As'> <Ma>"
        for i, r in enumerate(rows):
            r["N"] = str(i + 1)
            r["As"] = r.get("as_traccion", "")
            r["As'"] = r.get("as_compresion", "")
            elem = next((e for e in elementos if e.get("nombre") == r.get("elemento")), None)
            if elem and all(elem.get(k) for k in ("b", "h", "fc")):
                try:
                    r["n"] = round(n_from_fc(to_float(elem["fc"])), 4)
                    r["Mcr"] = round(mcr_tnm(to_float(elem["fc"]), to_float(elem["b"]), to_float(elem["h"])), 4)
                except (InvalidInput, ValueError, KeyError):
                    r["n"] = r.get("n", "")
                    r["Mcr"] = r.get("Mcr", "")
            else:
                r["n"] = r.get("n", "")
                r["Mcr"] = r.get("Mcr", "")
        return "Secciones Ie\n\n" + format_table(rows, columns=["N", "elemento", "seccion", "As", "As'", "n", "Mcr", "Ma"])
    if sub == "delete":
        if len(args) < 2:
            raise InvalidInput("Uso: cas inercia seccion delete <indice>")
        try:
            idx = int(args[1])
        except ValueError:
            raise InvalidInput("El índice debe ser un número.")
        rows = read_csv(project_path, "ie_secciones")
        if idx < 1 or idx > len(rows):
            raise InvalidInput(f"Índice {idx} inválido. Hay {len(rows)} sección(es).")
        rows.pop(idx - 1)
        write_csv(project_path, rows, "ie_secciones")
        return f"Sección {idx} eliminada."
    raise InvalidInput("Uso: cas inercia seccion add | list | delete <i>")
