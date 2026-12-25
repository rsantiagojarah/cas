"""Irregular systems: responsabilidad extraída del módulo handlers_irregular."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.cli.colors import heading, arrow, ok, dim
from axis.cli.tables import format_table
from axis.sismico.irregularidades_persistencia import guardar_analisis, actualizar_analisis
from axis.cli.irregular_context import _V, _cmd, _current_config, _get_project_path, _parse_float, _store
from axis.cli.irregular_input import _no_aplica_generico


def _cmd_sistemas_no_paralelos(args: list[str], edit_id: str | None = None) -> str:
    # Sistemas no paralelos no depende del sentido; no se pide X|Y.
    resto = args
    sentido = "-"
    if len(resto) == 1 and resto[0].lower() in ("no-aplica", "no_aplica"):
        return _no_aplica_generico("sistemas-no-paralelos", sentido, "Ip", 1.0, edit_id)
    if len(resto) != 1:
        raise InvalidInput(f"Uso: {_cmd()} sistemas-no-paralelos no-aplica  O  angulo")
    angulo = _parse_float(resto[0], "angulo")
    existe = angulo >= 30
    ip = 0.90 if existe else 1.0
    filas = [{"Angulo": angulo, "Irregular": "Si" if existe else "No"}]
    path = _get_project_path()
    datos = [angulo]
    if edit_id:
        actualizar_analisis(path, edit_id, "sistemas-no-paralelos", sentido, datos, ip, "Ip", filas, store_name=_store())
        msg_guardado = ""
    else:
        aid = guardar_analisis(path, "sistemas-no-paralelos", sentido, datos, ip, "Ip", filas, store_name=_store())
        msg_guardado = "\n" + ok(f"Guardado (id: {aid})")
    nota = ""
    if existe:
        nota = "\n" + dim("Verificar que los elementos no paralelos resistan mas del 10% de la cortante del piso.")
    lineas = [
        heading(f"Sistemas no paralelos ({_current_config().tabla_planta})\n"),
        dim("No aplica si angulo < 30 grados o si elementos no paralelos resisten < 10% cortante.\n"),
        format_table(filas),
        "",
        arrow("Factor Ip a usar: ") + str(ip),
    ]
    return "\n".join(lineas) + nota + msg_guardado


def _cmd_discontinuidad(args: list[str], edit_id: str | None = None) -> str:
    # Discontinuidad en sistemas resistentes no depende del sentido; no se pide X|Y.
    resto = args
    sentido = "-"
    if len(resto) == 1 and resto[0].lower() in ("no-aplica", "no_aplica"):
        path = _get_project_path()
        filas = [{"Piso": "-", "L": "-", "d": "-", "d/L%": "-", "Clasificacion": "No aplica", "Ia": "1.0"}]
        datos = [["no-aplica"]]
        if edit_id:
            actualizar_analisis(path, edit_id, "discontinuidad", sentido, datos, 1.0, "Ia", filas, store_name=_store())
            msg_guardado = ""
        else:
            aid = guardar_analisis(path, "discontinuidad", sentido, datos, 1.0, "Ia", filas, store_name=_store())
            msg_guardado = "\n" + ok(f"Guardado (id: {aid})")
        return (
            heading(f"Discontinuidad sistemas resistentes ({_current_config().tabla_altura})\n")
            + dim("No aplica: solo aplica cuando el elemento resiste mas del 10% de la fuerza cortante del piso.\n")
            + format_table(filas)
            + "\n\n"
            + arrow("Factor Ia a usar: ")
            + "1.0"
            + msg_guardado
        )
    if len(resto) < 2 or len(resto) % 2 != 0:
        raise InvalidInput(f"Uso: {_cmd()} discontinuidad no-aplica  O  L1 d1 L2 d2 ...")
    pares = [(resto[i], resto[i + 1]) for i in range(0, len(resto), 2)]
    datos = [(_parse_float(L, f"L{i+1}"), _parse_float(d, f"d{i+1}")) for i, (L, d) in enumerate(pares)]
    resultados = _V().verificar_discontinuidad_unificado_desalineamiento(datos)
    filas = [
        {"Piso": r["piso"], "L": r["L"], "d": r["d"], "d/L%": r["d/L%"], "Clasificacion": r["clasificacion"], "Ia": r["Ia"]}
        for r in resultados
    ]
    ia_edificio = min(r["Ia"] for r in resultados)
    path = _get_project_path()
    datos_guardar = [[L, d] for L, d in datos]
    if edit_id:
        actualizar_analisis(path, edit_id, "discontinuidad", sentido, datos_guardar, ia_edificio, "Ia", filas, store_name=_store())
        msg_guardado = ""
    else:
        aid = guardar_analisis(path, "discontinuidad", sentido, datos_guardar, ia_edificio, "Ia", filas, store_name=_store())
        msg_guardado = "\n" + ok(f"Guardado (id: {aid})")
    lineas = [
        heading(f"Discontinuidad sistemas resistentes ({_current_config().tabla_altura})\n"),
        dim("Solo aplica cuando el elemento resiste mas del 10% de la fuerza cortante del piso.\n"),
        dim("L=longitud elemento, d=distancia desalineamiento. Calcula d/L%. Si d/L>25% -> Discontinuidad (Ia=0.80).\n"),
        format_table(filas),
        "",
        arrow("Factor Ia a usar (el mas desfavorable): ") + str(ia_edificio),
    ]
    return "\n".join(lineas) + msg_guardado
