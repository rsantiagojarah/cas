"""Referencias de ejes declaradas por el usuario; no se deducen del nombre ni del resultado."""
from axis.core.exceptions import InvalidInput
from axis.core.database import read_csv
from axis.columnas.validation import number
from axis.cli.columnas_common import _project


def split_axes(args):
    args = list(args)
    axes = None
    if "EJES" in [str(arg).upper() for arg in args]:
        index = [str(arg).upper() for arg in args].index("EJES")
        if len(args) != index + 4:
            raise InvalidInput("EJES requiere giro_deg d2_m d3_m.")
        try:
            giro, d2, d3 = (number(value, "Ejes/origen") for value in args[index + 1:])
        except ValueError as exc:
            raise InvalidInput(str(exc)) from exc
        axes = dict(EjesConfirmados=True, Giro=giro, Origen2=d2, Origen3=d3)
        args = args[:index]
    return args, axes


def handle_columna_ejes(args):
    from axis.application.column_assignments import set_manual_axes

    if len(args) != 2:
        raise InvalidInput("Uso: columna ejes <UN|--todas> <ángulo global de +2>. Declara columna vertical con +1 hacia arriba.")
    project = _project()
    names = [args[0]]
    if args[0] == "--todas":
        names = sorted({row["Unique_Name"] for name in ("col_esfuerzos", "col_props") for row in read_csv(project, name)})
    try:
        set_manual_axes(project, names, args[1])
    except (ValueError, TypeError, OSError) as exc:
        raise InvalidInput(str(exc)) from exc
    return "Referencia manual guardada: columna vertical, +1 hacia arriba y ángulo global de +2 declarado."
