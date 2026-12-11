"""Comandos históricos de magnificación con referencias y datos actuales."""
from axis.cli.columnas_common import _project
from axis.cli.columnas_execution import execute_stage


def handle_columna_cm(args):
    return execute_stage(_project(), args, "cm")


def handle_columna_delta(args):
    return execute_stage(_project(), args, "delta")


def handle_columna_esfuerzos_finales(args):
    return execute_stage(_project(), args, "esfuerzos_finales")
