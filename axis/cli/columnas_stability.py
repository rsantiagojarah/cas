"""Comandos históricos de estabilidad delegados al caso de uso común."""
from axis.cli.columnas_common import _project
from axis.cli.columnas_execution import execute_stage


def handle_columna_q(args):
    return execute_stage(_project(), args, "q")


def handle_columna_esbeltez(args):
    return execute_stage(_project(), args, "esbeltez")


def handle_columna_segundo_orden(args):
    return execute_stage(_project(), args, "segundo_orden")
