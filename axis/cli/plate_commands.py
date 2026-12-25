"""Comandos del flujo integral de placas; dependencias de cálculo cargadas bajo demanda."""

from axis.core.exceptions import InvalidInput

HELP = """Flujo de muros estructurales:
  cas muros iniciar <config.json>          Asistente guiado en terminal; sin terminal crea una plantilla
  cas muros editar <config.json>           Editar materiales, tipos, factores, asignaciones y ejes mediante preguntas
  cas muros predimensionar <config.json>   Acero preliminar por núcleo, muro y piso
  cas muros verificar <config.json>        Leer CAD, generar PMM/c, verificar todo el lote y emitir Word
  cas muros reporte <results.json>         Regenerar Word desde resultados guardados, sin consultar modelos
  cas muros ejemplo <carpeta_nueva>         Crear un DXF con dos tipos, CSV y configuración sintéticos

iniciar/editar: --asistente fuerza las preguntas; iniciar --plantilla conserva la plantilla sin preguntas.
Unidades y capas están documentadas en docs/flujo-placas.md. No ejecuta análisis ETABS ni edita CAD.
"""


def handle_plates(arguments):
    if not arguments or arguments[0].lower() in ("help", "-h", "--help"):
        return HELP
    if len(arguments) not in (2, 3):
        raise InvalidInput(HELP)
    action, path = arguments[:2]
    option = arguments[2] if len(arguments) == 3 else None
    if option and (action not in ("iniciar", "editar") or option not in ("--asistente", "--plantilla")):
        raise InvalidInput(HELP)
    if action == "editar" and option == "--plantilla":
        raise InvalidInput("editar requiere el asistente; --plantilla solo está disponible para iniciar.")
    try:
        if action in ("iniciar", "editar"):
            import sys

            interactive = option == "--asistente" or (option != "--plantilla" and sys.stdin.isatty())
            if interactive:
                from axis.cli.wall_setup import run_setup

                return run_setup(path, edit=action == "editar")
            if action == "editar":
                raise InvalidInput("Use una terminal interactiva o cas muros editar <config.json> --asistente.")
            from axis.data.plate_example import write_template

            return f"Plantilla creada: {write_template(path)}\nPara completarla con preguntas: cas muros editar \"{path}\" --asistente"
        if action == "ejemplo":
            from axis.data.plate_example import create_example

            return f"Ejemplo sintético creado: {create_example(path, multiple_types=True)}"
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
