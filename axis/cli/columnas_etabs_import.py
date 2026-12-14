"""Entrada CLI de importación transaccional, sin capturas parciales."""
from axis.core.exceptions import InvalidInput
from axis.cli.columnas_common import _project
from axis.cli.columnas_bd_options import extract_bd_options


def handle_columna_etabs_import(args):
    from axis.application.column_import import import_columns

    values, options, _ = extract_bd_options(args)
    if "--cortante" in values:
        values.remove("--cortante")
        options["include_shear"] = True
    combinations = None
    if "--combinaciones" in values:
        index = values.index("--combinaciones")
        if index + 1 >= len(values):
            raise InvalidInput("--combinaciones requiere nombres separados por comas.")
        combinations = [name.strip() for name in values[index + 1].split(",") if name.strip()]
        del values[index:index + 2]
    if len(values) not in (0, 2):
        raise InvalidInput("Uso: columna etabs-import [R_X R_Y] [--combinaciones U1,U2] [--bd auto|valor] [--fraccion-viva 0..1]")
    try:
        counts = import_columns(_project(), *(values or [8, 8]), combinations=combinations, **options)
    except (ValueError, TypeError, OSError) as exc:
        raise InvalidInput(f"Importación cancelada: {exc}") from exc
    lines = [f"  {name}: {count} registros" for name, count in counts.items()]
    return "Importacion desde ETABS\n\n" + "\n".join(lines) + (
        "\n\nPropiedades leídas del modelo: revise columna props-list para ver datos pendientes."
        "\nBd: --bd auto --fraccion-viva 0..1 calcula desde los casos; --bd valor permite una adopción manual."
        "\nComplete con props/props-bulk --actualizar y asigne superficies con sus ejes; luego ejecute cas columna diseno."
    )
