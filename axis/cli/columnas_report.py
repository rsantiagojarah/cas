"""Memoria compacta predeterminada; exportación exhaustiva histórica con --completo."""
from axis.core.exceptions import InvalidInput
from axis.cli.columnas_common import _project
from axis.cli.columnas_report_assets import _generar_docx_columnas, _imagenes_diagramas_columnas
from axis.application.column_report import generate_column_report


def handle_columna_report(args: list[str]) -> str:
    arguments = list(args)
    complete = "--completo" in arguments
    if complete:
        arguments.remove("--completo")
    if "--compacto" in arguments:
        if complete:
            raise InvalidInput("Seleccione --compacto o --completo.")
        arguments.remove("--compacto")
    if len(arguments) > 1 or any(arg.startswith("--") for arg in arguments):
        raise InvalidInput("Uso: cas columna report [nombre] [--compacto|--completo]")
    try:
        return generate_column_report(_project(), arguments[0] if arguments else "general", complete=complete,
                                      figure_builder=_imagenes_diagramas_columnas, word_builder=_generar_docx_columnas)
    except (ValueError, OSError) as exc:
        raise InvalidInput(f"No se pudo generar el reporte desde el diseño guardado: {exc}") from exc
