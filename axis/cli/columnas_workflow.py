"""Flujo de columnas con asignaciones explícitas; nunca sustituye secciones por la primera disponible."""
from axis.core.exceptions import InvalidInput
from axis.core.database import read_json
from axis.cli.columnas_common import _project
from axis.cli.columnas_execution import execute_stage
from axis.cli.columnas_etabs_import import handle_columna_etabs_import
from axis.cli.columnas_bd_options import extract_bd_options


def handle_columna_diseno(args):
    return execute_stage(_project(), args)


def handle_columna_etabs_diseno(args):
    values, _, adoption = extract_bd_options(args)
    scope = []
    if "--station0" in values:
        values.remove("--station0")
        scope = ["--station0"]
    cad_path = None
    if "--cad" in values:
        index = values.index("--cad")
        if index + 1 >= len(values):
            raise InvalidInput("--cad requiere una configuración de secciones.")
        cad_path = values[index + 1]
        from axis.data.column_cad_config import read_config

        try:
            read_config(cad_path)
        except (ValueError, OSError) as exc:
            raise InvalidInput(str(exc)) from exc
        del values[index:index + 2]
    combinations = []
    if "--combinaciones" in values:
        index = values.index("--combinaciones")
        if index + 1 >= len(values):
            raise InvalidInput("--combinaciones requiere nombres separados por comas.")
        combinations = values[index:index + 2]
        del values[index:index + 2]
    if len(values) not in (0, 2, 3):
        raise InvalidInput("Uso: columna etabs-diseno [R_X R_Y] [diagrama_default] [--station0]")
    if len(values) == 3:
        # Se conserva el argumento histórico, pero deja de reparar/asignar secciones arbitrariamente.
        diagramas = read_json(_project(), "diagramas.json") or {}
        name = values[2]
        if not diagramas.get(name + "_nominal") or not diagramas.get(name + "_ultimo"):
            raise InvalidInput(f"Diagrama inexistente o incompleto: {name}. No se reemplaza por otro.")
        default = values.pop()
    else:
        default = None
    message = handle_columna_etabs_import(values + combinations + adoption)
    if default:
        from axis.application.column_assignments import assign_diagrams
        from axis.core.database import read_csv

        names = sorted({row["Unique_Name"] for row in read_csv(_project(), "col_esfuerzos")})
        assign_diagrams(_project(), names, default, only_missing=True)
        message += "\nAsignación explícita del diagrama indicado; confirme sus ejes/origen antes de verificar."
    return message + "\n\n" + handle_columna_diseno(scope + (["--cad", cad_path] if cad_path else []))
