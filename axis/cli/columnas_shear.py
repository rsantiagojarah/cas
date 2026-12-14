"""Entrada pública del diseño transversal de columnas con configuración guiada."""
from axis.core.exceptions import InvalidInput
from axis.cli.columnas_common import _project


def handle_columna_cortante(args):
    args = list(args)
    action = args.pop(0) if args else "verificar"
    try:
        if action in ("iniciar", "editar") and len(args) == 1:
            from axis.cli.columnas_shear_setup import run_shear_setup

            return run_shear_setup(_project(), args[0], edit=action == "editar")
        if action == "usar" and len(args) == 1:
            from axis.application.column_shear import activate_shear

            config = activate_shear(_project(), args[0])
            return f"Cortante activo: {len(config['columns'])} columnas/pisos. Ejecute columna diseno."
        if action == "importar" and not args:
            from axis.application.column_shear import import_shear

            return f"Cortantes actualizados desde ETABS: {import_shear(_project())} filas; modelo conservado."
        if action in ("diseno", "verificar") and not args:
            from axis.application.column_design import run_column_design
            from axis.data.column_project import read_inputs
            from axis.reportes.column_shear_text import render_shear_text

            if not read_inputs(_project()).get("shear"):
                raise ValueError("Configure el armado con columna cortante iniciar cortante.json.")
            return render_shear_text(run_column_design(_project()))
        raise ValueError("Uso: columna cortante iniciar|editar|usar <cortante.json>, importar o verificar.")
    except (ValueError, TypeError, KeyError, OSError) as exc:
        raise InvalidInput(str(exc)) from exc
