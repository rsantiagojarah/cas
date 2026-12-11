"""Entrada CAD del flujo existente de columnas; dependencias cargadas al ejecutar."""
import sys
from axis.core.exceptions import InvalidInput
from axis.cli.columnas_common import _project


def setup(arguments, *, edit=False):
    if len(arguments) not in (1, 2) or (len(arguments) == 2 and arguments[1] not in ("--asistente", "--plantilla")):
        raise InvalidInput("Uso: columna iniciar|editar <columnas.json> [--asistente|--plantilla]")
    path, option = arguments[0], arguments[1] if len(arguments) == 2 else None
    if edit and option == "--plantilla":
        raise InvalidInput("editar requiere el asistente.")
    try:
        if option == "--asistente" or (option != "--plantilla" and sys.stdin.isatty()):
            from axis.cli.columnas_cad_setup import run_setup

            return run_setup(_project(), path, edit=edit)
        if edit:
            raise InvalidInput("Use una terminal interactiva o --asistente.")
        from axis.data.column_cad_config import template, validate_config
        from axis.data.config_store import save_setup

        save_setup(path, template(), validator=validate_config)
        return f"Plantilla creada: {path}. Complete los datos con columna editar."
    except (ValueError, OSError) as exc:
        raise InvalidInput(str(exc)) from exc


def handle_columna_iniciar(args):
    return setup(args)


def handle_columna_editar(args):
    return setup(args, edit=True)


def handle_columna_superficies(args):
    if len(args) != 1:
        raise InvalidInput("Uso: columna superficies <columnas.json>")
    from axis.application.column_fibers import refresh_surfaces

    try:
        bundles = refresh_surfaces(_project(), args[0])
    except (ValueError, TypeError, OSError) as exc:
        raise InvalidInput(str(exc)) from exc
    lines = []
    for name, bundle in bundles.items():
        if bundle.get("error"):
            lines.append(f"{name}: SIN VERIFICAR - {bundle['error']}")
        else:
            prop = bundle["properties"]
            matrix = prop["inertia_cm4"]
            lines.append(f"{name}: nominal={len(bundle['nominal'])}, diseño={len(bundle['ultimate'])} puntos; "
                         f"Ag={prop['area_cm2']:.3f} cm², I22={matrix[1][1]:.3f}, I33={matrix[0][0]:.3f} cm⁴")
    return "Superficies CAD por fibras: +2 derecha, +3 arriba.\n" + "\n".join(lines)
