"""Composición CLI común para todas las etapas, sin usar otros handlers como servicios."""
from axis.core.exceptions import InvalidInput
from axis.application.column_design import run_column_design
from axis.reportes.column_design_text import render_design, render_stage


def execute_stage(project, args, stage=None):
    args = list(args)
    options = {}
    if "--progreso" in args:
        from axis.cli.columnas_progress import show_progress

        args.remove("--progreso")
        options["progress"] = show_progress
    if "--cad" in args:
        index = args.index("--cad")
        if index + 1 >= len(args):
            raise InvalidInput("--cad requiere la configuración de tipos CAD.")
        from axis.application.column_fibers import activate_config

        try:
            activate_config(project, args[index + 1])
        except (ValueError, OSError) as exc:
            raise InvalidInput(str(exc)) from exc
        del args[index:index + 2]
    if "--cortante" in args:
        index = args.index("--cortante")
        if index + 1 >= len(args):
            raise InvalidInput("--cortante requiere la configuración de estribos.")
        from axis.application.column_shear import activate_shear

        try:
            activate_shear(project, args[index + 1])
        except (ValueError, OSError) as exc:
            raise InvalidInput(str(exc)) from exc
        del args[index:index + 2]
    if any(arg != "--station0" for arg in args):
        raise InvalidInput("Opciones admitidas: --station0, --progreso, --cad ruta y --cortante ruta.")
    try:
        data = run_column_design(project, through=stage or "resumen_pm", scope="station0" if args else "all", **options)
    except (ValueError, TypeError, KeyError, OSError) as exc:
        raise InvalidInput(str(exc)) from exc
    return render_stage(data, stage) if stage else render_design(data)
