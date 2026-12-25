"""Resumen consumido del cálculo guardado; no reutiliza CSV sueltos desactualizados."""
from axis.core.exceptions import InvalidInput
from axis.data.column_project import load_design
from axis.reportes.column_design_text import render_stage
from axis.cli.columnas_common import _project


def handle_columna_resumen(args):
    if args:
        raise InvalidInput("Uso: columna resumen")
    try:
        data = load_design(_project())
        if "resumen_pm" not in data["tables"]:
            from axis.cli.columnas_execution import execute_stage

            return execute_stage(_project(), [], "resumen_pm")
        return render_stage(data, "resumen_pm")
    except (ValueError, OSError) as exc:
        raise InvalidInput(str(exc)) from exc
