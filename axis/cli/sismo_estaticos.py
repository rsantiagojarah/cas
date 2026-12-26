"""Entrada CLI del patrón estático por diferencias de cortantes espectrales."""

from axis.core.exceptions import InvalidInput


HELP = """Generación estática E.030 2026, opción 1 (diferencias de cortantes espectrales).
  cas sismo 2026 estaticos generar
  cas sismo 2026 estaticos generar --aplicar --aceptar-tablas-pendientes
  cas sismo 2026 estaticos generar --aplicar --aceptar-tablas-pendientes --analizar
Por defecto revisa y guarda el plan; no modifica ETABS ni ejecuta análisis.
Requiere análisis CAS X/Y del modelo actual con verificación de cortante mínimo.
Opciones: --analisis-x <id>, --analisis-y <id>, --excentricidad <0.05>, --ortogonal <0.30>.
Casos espectrales puros alternativos: --espectro-x <caso> --espectro-y <caso>.
--aplicar guarda un respaldo y crea User Loads, casos lineales y combinaciones firmadas.
--aceptar-tablas-pendientes reconoce que la API CSI importa TODAS las tablas pendientes.
--analizar vuelve a ejecutar los casos necesarios y contrasta los cortantes resultantes.
No representa la simultaneidad modal original. Un único diafragma rígido por piso.
"""


def handle_sismo_estaticos(args, project=None):
    if not args or args[0].lower() == "help" or any(arg in ("-h", "--help") for arg in args):
        return HELP
    if args[0].lower() != "generar":
        raise InvalidInput(HELP)
    flags = {"--aplicar": "apply", "--analizar": "analyze", "--aceptar-tablas-pendientes": "accept_pending"}
    options = {"--analisis-x": "analysis_x", "--analisis-y": "analysis_y",
               "--excentricidad": "eccentricity", "--ortogonal": "orthogonal",
               "--espectro-x": "spectrum_x", "--espectro-y": "spectrum_y"}
    values, index = {}, 1
    while index < len(args):
        argument = args[index]
        if argument in flags:
            name, value = flags[argument], True
        elif argument in options and index + 1 < len(args):
            name, value = options[argument], args[index + 1]
            index += 1
            if name in ("eccentricity", "orthogonal"):
                try:
                    value = float(value)
                except ValueError as exc:
                    raise InvalidInput(f"{argument} requiere un número.") from exc
        else:
            raise InvalidInput(f"Opción desconocida o incompleta: {argument}.\n{HELP}")
        if name in values:
            raise InvalidInput(f"Opción repetida: {argument}.")
        values[name] = value
        index += 1
    from axis.application.seismic_statics import generate_statics
    from axis.reportes.seismic_statics import render_plan

    try:
        return render_plan(generate_statics(project, **values))
    except (ValueError, FileExistsError) as exc:
        raise InvalidInput(str(exc)) from exc
