"""Comandos del flujo integral de placas; dependencias de cálculo cargadas bajo demanda."""

from axis.core.exceptions import InvalidInput

HELP = """Flujo de placas:
  cas placas iniciar <config.json>          Crear plantilla, con ejes pendientes de confirmar
  cas placas predimensionar <config.json>   Acero preliminar por núcleo, placa y piso
  cas placas verificar <config.json>        Leer CAD, generar PMM/c, verificar todo el lote y emitir Word
  cas placas reporte <results.json>         Regenerar Word desde resultados guardados, sin consultar modelos
  cas placas ejemplo <carpeta_nueva>         Crear DXF, CSV y configuración sintéticos de demostración

Unidades y capas están documentadas en docs/flujo-placas.md. No ejecuta análisis ETABS ni edita CAD.
"""


def handle_plates(arguments):
    if not arguments or arguments[0].lower() in ("help", "-h", "--help"):
        return HELP
    if len(arguments) != 2:
        raise InvalidInput(HELP)
    action, path = arguments
    try:
        if action == "iniciar":
            from axis.data.plate_example import write_template

            return f"Plantilla creada: {write_template(path)}\nComplete las correspondencias y confirme los ejes antes de calcular."
        if action == "ejemplo":
            from axis.data.plate_example import create_example

            return f"Ejemplo sintético creado: {create_example(path)}"
        if action in ("verificar", "predimensionar"):
            from axis.application.plate_workflow import run_workflow

            result = run_workflow(path, "verify" if action == "verificar" else "predimension")
            return f"Resultados guardados: {result}\nReporte Word: {result.parent/'reporte_placas.docx'}"
        if action == "reporte":
            from axis.application.plate_workflow import regenerate_report

            return f"Reporte regenerado: {regenerate_report(path)}"
    except (ValueError, KeyError, TypeError, OSError) as exc:
        raise InvalidInput(str(exc)) from exc
    raise InvalidInput(HELP)
