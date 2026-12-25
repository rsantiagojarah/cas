"""Irregular torsion: responsabilidad extraída del módulo handlers_irregular."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.cli.colors import heading, arrow, ok, dim
from axis.cli.tables import format_table
from axis.sismico.irregularidades_persistencia import guardar_analisis, actualizar_analisis
from axis.cli.irregular_context import (
    _V,
    _cmd,
    _current_config,
    _extraer_sentido,
    _get_project_path,
    _parse_float,
    _salida_verificacion,
    _store,
)


def _cmd_torsional(args: list[str], edit_id: str | None = None) -> str:
    sentido, resto = _extraer_sentido(args)
    # Caso 1: no-aplica (Delta_max <= 50% Delta_perm en todo el edificio)
    if len(resto) == 1 and resto[0].lower() in ("no-aplica", "no_aplica"):
        path = _get_project_path()
        filas = [{"Piso": "-", "Delta_max": "-", "Delta_prom": "-", "Ratio": "-", "Irregular": "No aplica", "Extrema": "-"}]
        datos = [["no-aplica"]]
        if edit_id:
            actualizar_analisis(path, edit_id, "torsional", sentido, datos, 1.0, "Ip", filas, store_name=_store())
            msg_guardado = ""
        else:
            aid = guardar_analisis(path, "torsional", sentido, datos, 1.0, "Ip", filas, store_name=_store())
            msg_guardado = "\n" + ok(f"Guardado (id: {aid})")
        return (
            heading(f"Irregularidad torsional ({_current_config().tabla_planta}) - Sentido {sentido}\n")
            + dim("No aplica: desplazamiento relativo de entrepiso <= 50% del permisible (Tabla 11).\n")
            + format_table(filas)
            + "\n\n"
            + arrow("Factor Ip a usar: ")
            + "1.0"
            + msg_guardado
        )
    # u_a u_b por piso (desplazamientos absolutos por nivel)
    if len(resto) < 2 or len(resto) % 2 != 0:
        raise InvalidInput(f"Uso: {_cmd()} torsional X|Y no-aplica\n" f"  O: {_cmd()} torsional X|Y u_a1 u_b1 u_a2 u_b2 ...")
    abs_a, abs_b = [], []
    for i in range(0, len(resto), 2):
        ua = _parse_float(resto[i], f"u_a{i//2+1}")
        ub = _parse_float(resto[i + 1], f"u_b{i//2+1}")
        abs_a.append(ua)
        abs_b.append(ub)
    pares = _V().calcular_relativos_desde_absolutos(abs_a, abs_b)
    resultados = _V().verificar_torsional_todos(pares)
    filas = []
    for i, r in enumerate(resultados):
        irregular = "Si" if r["existe"] else "No"
        extrema = "Si" if r["extrema"] else "No"
        ratio = r["ratio"] if r["ratio"] is not None else "-"
        filas.append(
            {
                "Piso": r["piso"],
                "da": round(pares[i][0], 6),
                "db": round(pares[i][1], 6),
                "Delta_max": r["delta_max"],
                "Delta_prom": r["delta_prom"],
                "Ratio": ratio,
                "Irregular": irregular,
                "Extrema": extrema,
            }
        )
    existe_alguna = any(r["existe"] for r in resultados)
    extrema_alguna = any(r["extrema"] for r in resultados)
    ip = 0.60 if extrema_alguna else (0.75 if existe_alguna else 1.0)
    path = _get_project_path()
    datos = [[da, db] for (da, db) in pares]
    if edit_id:
        actualizar_analisis(path, edit_id, "torsional", sentido, datos, ip, "Ip", filas, store_name=_store())
        msg_guardado = ""
    else:
        aid = guardar_analisis(path, "torsional", sentido, datos, ip, "Ip", filas, store_name=_store())
        msg_guardado = "\n" + ok(f"Guardado (id: {aid})")
    lineas = [
        heading(f"Irregularidad torsional ({_current_config().tabla_planta}) - Sentido {sentido}\n"),
        dim("Criterio solo aplica si desplazamiento relativo de entrepiso > 50% del permisible (Tabla 11).\n"),
        dim("Calculados desde absolutos. da, db = relativos por piso. Ratio = Delta_max/Delta_prom.\n"),
        format_table(filas),
        "",
        arrow("Existe irregularidad en algun piso: ") + _salida_verificacion(existe_alguna),
        arrow("Existe irregularidad extrema en algun piso: ") + _salida_verificacion(extrema_alguna),
        "",
        arrow("Factor Ip a usar: ") + str(ip),
    ]
    return "\n".join(lineas) + msg_guardado
