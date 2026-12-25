"""Capacidades y verificación: toda demanda conserva un resultado, incluso si falta información."""
from axis.cli.columnas_common import _project
from axis.cli.columnas_execution import execute_stage


def handle_columna_mn(args):
    return execute_stage(_project(), args, "momentos_nominales")


def handle_columna_estados(args):
    return execute_stage(_project(), args, "estados_sismicos")


def handle_columna_verificacion(args):
    return execute_stage(_project(), args, "verificacion_pm")
