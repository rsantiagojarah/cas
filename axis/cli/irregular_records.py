"""Irregular records: responsabilidad extraída del módulo handlers_irregular."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.cli.colors import heading
from axis.cli.tables import format_table
from axis.sismico.irregularidades_persistencia import listar_analisis, obtener_analisis, eliminar_analisis
from axis.cli.irregular_context import _cmd, _get_project_path, _store


def _cmd_list(args: list[str]) -> str:
    path = _get_project_path()
    tipo = args[0].lower() if args and args[0].lower() not in ("x", "y") else None
    sentido = args[1].upper() if len(args) > 1 and args[1].upper() in ("X", "Y") else None
    if args and args[0].upper() in ("X", "Y") and not tipo:
        sentido = args[0].upper()
    items = listar_analisis(path, tipo, sentido, store_name=_store())
    if not items:
        return "No hay analisis guardados."
    filas = [
        {"ID": a["id"], "Tipo": a["tipo"], "Sentido": a["sentido"], "Factor": a["factor"] if a["factor"] is not None else "Pendiente",
         "Fecha": a.get("timestamp", "")[:19]}
        for a in items
    ]
    return heading("Analisis de irregularidades guardados\n") + format_table(filas)


def _cmd_show(args: list[str]) -> str:
    path = _get_project_path()
    aid = args[0] if args else None
    if not aid:
        items = listar_analisis(path, store_name=_store())
        if not items:
            return "No hay analisis guardados."
        aid = items[-1]["id"]
    a = obtener_analisis(path, aid, store_name=_store())
    if not a:
        return f"Analisis '{aid}' no encontrado."
    if a.get("factor") is None:
        meta = a["metadata"]
        return "\n".join(["Areas preliminares. Ia pendiente.", meta["modelo"],
                          format_table(a["filas"], decimal_places=4), *meta["avisos"]])
    lineas = [
        heading(f"Analisis {a['id']} - {a['tipo']} sentido {a['sentido']}\n"),
        f"Factor {a.get('factor_tipo', 'Ia')}: {a['factor']}",
        "",
        format_table(a.get("filas", []), decimal_places=1),
    ]
    return "\n".join(lineas)


def _cmd_delete(args: list[str]) -> str:
    if not args:
        raise InvalidInput(f"Uso: {_cmd()} delete <id>")
    path = _get_project_path()
    if eliminar_analisis(path, args[0], store_name=_store()):
        return f"Analisis '{args[0]}' eliminado."
    return f"Analisis '{args[0]}' no encontrado."
