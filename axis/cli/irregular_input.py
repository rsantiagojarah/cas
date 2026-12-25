"""Irregular input: responsabilidad extraída del módulo handlers_irregular."""

from __future__ import annotations
from axis.cli.colors import heading, arrow, ok, dim
from axis.cli.tables import format_table
from axis.sismico.irregularidades_persistencia import guardar_analisis, actualizar_analisis
from axis.cli.irregular_context import _get_project_path, _store


def _no_aplica_generico(tipo: str, sentido: str, factor_tipo: str, factor: float, edit_id: str | None) -> str:
    """Salida generica para no-aplica en cualquier tipo de irregularidad."""
    path = _get_project_path()
    filas = [{"Irregular": "No aplica"}]
    datos = [["no-aplica"]]
    if edit_id:
        actualizar_analisis(path, edit_id, tipo, sentido, datos, factor, factor_tipo, filas, store_name=_store())
        msg_guardado = ""
    else:
        aid = guardar_analisis(path, tipo, sentido, datos, factor, factor_tipo, filas, store_name=_store())
        msg_guardado = "\n" + ok(f"Guardado (id: {aid})")
    titulo = f"{tipo.replace('-', ' ').title()}" + (f" - Sentido {sentido}\n" if sentido != "-" else "\n")
    return (
        heading(titulo)
        + dim("No aplica: no existe irregularidad de este tipo.\n")
        + format_table(filas)
        + "\n\n"
        + arrow(f"Factor {factor_tipo} a usar: ")
        + str(factor)
        + msg_guardado
    )
