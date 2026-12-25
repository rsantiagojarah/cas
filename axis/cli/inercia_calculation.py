"""Inercia calculation: responsabilidad extraída del módulo handlers_inercia."""

from __future__ import annotations
from axis.core.exceptions import NoActiveProject, InvalidInput
from axis.core.project import get_active_project_path
from axis.core.database import read_csv
from axis.core.utils import to_float
from axis.engine.engine import run
from axis.cli.tables import format_table
from axis.cli.handlers import get_base_path
from axis.operations.inercia_fisurada_calculos import CASOS_IE, ie_promedio
from axis.cli.inercia_common import FLUJO_IE_PROMEDIO
from axis.cli.inercia_input import _datos_ie_desde_elemento


def handle_ie_calcular(args: list[str]) -> str:
    """cas inercia calcular [nombre]  -> tabla elementos, tabla Ie por sección, Ie_promedio."""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    elementos = read_csv(project_path, "ie_elementos")
    secciones_raw = read_csv(project_path, "ie_secciones")
    if not elementos:
        raise InvalidInput("No hay elementos. Use: cas inercia define <nombre> <caso>")
    filtro = args[0] if args else None
    if filtro:
        elementos = [e for e in elementos if e.get("nombre") == filtro]
        if not elementos:
            raise InvalidInput(f"No existe elemento '{filtro}'.")
    tabla_elementos = []
    for i, e in enumerate(elementos):
        e["N"] = str(i + 1)
        tabla_elementos.append(
            {
                "N": e["N"],
                "nombre": e.get("nombre", ""),
                "caso": e.get("caso", ""),
                "b": e.get("b", ""),
                "h": e.get("h", ""),
                "d": e.get("d", ""),
                "d_prima": e.get("d_prima", ""),
                "fc": e.get("fc", ""),
            }
        )
    tabla_ie = []
    ie_promedios = []
    for elem in elementos:
        nombre_e = elem.get("nombre", "")
        caso = elem.get("caso", "")
        if not all(elem.get(k) for k in ("b", "h", "d", "d_prima", "fc")):
            raise InvalidInput(
                f"Elemento '{nombre_e}' sin b,h,d,d',fc. Redefina con: cas inercia define <nombre> <caso> <b> <h> <d> <d'> <fc>"
            )
        datos = _datos_ie_desde_elemento(elem)
        req_secciones = CASOS_IE.get(caso, {}).get("secciones", [])
        secciones_elem = [s for s in secciones_raw if s.get("elemento") == nombre_e]
        valores_ie = {}
        for s in secciones_elem:
            sec = s.get("seccion", "")
            data = {
                "b": datos["b"],
                "d": datos["d"],
                "d_prima": datos["d_prima"],
                "as_traccion": to_float(s.get("as_traccion")),
                "as_compresion": to_float(s.get("as_compresion"), 0),
                "n": datos["n"],
                "ma": to_float(s.get("Ma")),
                "mcr": datos["mcr"],
                "ig": datos["ig_m4"],
            }
            out = run("inercia", "fisurada", data)
            ie_m4 = out.get("Ie_m4")
            if ie_m4 is None:
                raise InvalidInput(f"Sección {nombre_e}/{sec}: no se obtuvo Ie (revise Ma).")
            valores_ie[sec] = ie_m4
            tabla_ie.append(
                {
                    "elemento": nombre_e,
                    "seccion": sec,
                    "Ie_m4": round(ie_m4, 6),
                    "Mcr": round(datos["mcr"], 4),
                    "Ma": round(to_float(s.get("Ma")), 4),
                    "n": round(datos["n"], 4),
                    "As": round(to_float(s.get("as_traccion")), 2),
                    "As'": round(to_float(s.get("as_compresion"), 0), 2),
                }
            )
        for sec in req_secciones:
            if sec not in valores_ie:
                raise InvalidInput(f"Falta sección '{sec}' para elemento '{nombre_e}'.")
        prom = ie_promedio(caso, valores_ie)
        ig_m4 = datos["ig_m4"]
        ratio = round(prom / ig_m4, 4) if ig_m4 and ig_m4 > 0 else ""
        ie_promedios.append(
            {
                "elemento": nombre_e,
                "caso": caso,
                "Ig_m4": round(ig_m4, 6),
                "Ie_promedio_m4": round(prom, 6),
                "Ie/Ig": ratio,
            }
        )
    cols_elem = ["N", "nombre", "caso", "b", "h", "d", "d_prima", "fc"]
    cols_ie = ["elemento", "seccion", "Mcr", "Ma", "n", "As", "As'", "Ie_m4"]
    cols_prom = ["elemento", "caso", "Ig_m4", "Ie_promedio_m4", "Ie/Ig"]
    out_text = FLUJO_IE_PROMEDIO + "Elementos (Ie ponderado E.060)\n\n"
    out_text += format_table(tabla_elementos, columns=cols_elem) + "\n\n"
    out_text += "Ie por sección (m4)\n\n"
    out_text += format_table(tabla_ie, columns=cols_ie) + "\n\n"
    out_text += "Ie promedio (m4)\n\n"
    out_text += format_table(ie_promedios, columns=cols_prom)
    return out_text
