"""Actualización explícita de propiedades individuales o por grupo sin repetir la geometría."""
from axis.application.column_properties import update_properties
from axis.cli.columnas_properties_values import parse_updates
from axis.core.exceptions import InvalidInput


def update_command(project, arguments):
    args = list(arguments)
    story = None
    if "--story" in args:
        index = args.index("--story")
        if index + 1 >= len(args):
            raise InvalidInput("--story requiere un piso.")
        story = args[index + 1]
        del args[index:index + 2]
    index = args.index("--actualizar")
    names = [name for name in args[:index] if name != "--"]
    if not names or (any(name.startswith("--") for name in names) and names != ["--todas"]):
        raise InvalidInput("Uso: columna props|props-bulk <UN...|--todas> --actualizar --bd valor [--k2 ... --lu2 ...]")
    values = parse_updates(args[index + 1:])
    try:
        count = update_properties(project, names, values, story)
    except (ValueError, OSError) as exc:
        raise InvalidInput(str(exc)) from exc
    return f"Propiedades actualizadas en {count} columna(s). Consulte columna props-list para ver datos pendientes."
