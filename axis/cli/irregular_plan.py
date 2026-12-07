"""Irregular plan: responsabilidad extraída del módulo handlers_irregular."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.cli.colors import heading, arrow, ok, dim
from axis.cli.tables import format_table
from axis.sismico.irregularidades_persistencia import guardar_analisis, actualizar_analisis
from axis.cli.irregular_context import _V, _cmd, _current_config, _diafragma_criterio_txt, _get_project_path, _parse_float, _store
from axis.cli.irregular_input import _no_aplica_generico


def _criterio_esquinas_txt() -> str:
    return (
        f"Criterio {_current_config().norma_label} {_current_config().tabla_planta}: existe irregularidad cuando "
        "la dimension del entrante es mayor al 20% de la dimension total en planta en AMBAS "
        "direcciones (A y B). %A = (ea/ta)*100; %B = (eb/tb)*100."
    )


def _cmd_esquinas_entrantes(args: list[str], edit_id: str | None = None) -> str:
    # Esquinas entrantes no depende del sentido sísmico; no se pide X|Y.
    resto = args
    sentido = "-"
    if len(resto) == 1 and resto[0].lower() in ("no-aplica", "no_aplica"):
        path = _get_project_path()
        filas = [{"Irregular": "No aplica"}]
        datos = [["no-aplica"]]
        if edit_id:
            actualizar_analisis(path, edit_id, "esquinas-entrantes", sentido, datos, 1.0, "Ip", filas, store_name=_store())
            msg_guardado = ""
        else:
            aid = guardar_analisis(path, "esquinas-entrantes", sentido, datos, 1.0, "Ip", filas, store_name=_store())
            msg_guardado = "\n" + ok(f"Guardado (id: {aid})")
        return (
            heading(f"Esquinas entrantes ({_current_config().tabla_planta})\n")
            + dim(_criterio_esquinas_txt() + "\n")
            + dim("No aplica: no existe irregularidad de este tipo.\n")
            + format_table(filas)
            + "\n\n"
            + arrow("Factor Ip a usar: ")
            + "1.0"
            + msg_guardado
        )
    if len(resto) < 4 or len(resto) % 4 != 0:
        raise InvalidInput(f"Uso: {_cmd()} esquinas-entrantes no-aplica  O  ea1 eb1 ta1 tb1 ea2 eb2 ta2 tb2 ...")
    datos = []
    for i in range(0, len(resto), 4):
        datos.append(
            (
                _parse_float(resto[i], f"ea{i//4+1}"),
                _parse_float(resto[i + 1], f"eb{i//4+1}"),
                _parse_float(resto[i + 2], f"ta{i//4+1}"),
                _parse_float(resto[i + 3], f"tb{i//4+1}"),
            )
        )
    resultados = _V().verificar_esquinas_entrantes_todos(datos)
    filas = []
    for i, r in enumerate(resultados):
        ea, eb, ta, tb = datos[i]
        filas.append(
            {
                "Piso": r["piso"],
                "ea": round(ea, 4),
                "eb": round(eb, 4),
                "ta": round(ta, 4),
                "tb": round(tb, 4),
                "%A": r["pct_a"],
                "%B": r["pct_b"],
                "Irregular": "Si" if r["existe"] else "No",
            }
        )
    existe_alguna = any(r["existe"] for r in resultados)
    ip = 0.90 if existe_alguna else 1.0
    path = _get_project_path()
    if edit_id:
        actualizar_analisis(path, edit_id, "esquinas-entrantes", sentido, [list(d) for d in datos], ip, "Ip", filas, store_name=_store())
        msg_guardado = ""
    else:
        aid = guardar_analisis(path, "esquinas-entrantes", sentido, [list(d) for d in datos], ip, "Ip", filas, store_name=_store())
        msg_guardado = "\n" + ok(f"Guardado (id: {aid})")
    lineas = [
        heading(f"Esquinas entrantes ({_current_config().tabla_planta})\n"),
        dim(_criterio_esquinas_txt() + "\n"),
        format_table(filas),
        "",
        arrow("Factor Ip a usar: ") + str(ip),
    ]
    return "\n".join(lineas) + msg_guardado


def _cmd_diafragma(args: list[str], edit_id: str | None = None) -> str:
    # Discontinuidad del diafragma no depende del sentido; no se pide X|Y.
    resto = args
    sentido = "-"
    if len(resto) == 1 and resto[0].lower() in ("no-aplica", "no_aplica"):
        return _no_aplica_generico("diafragma", sentido, "Ip", 1.0, edit_id)
    if len(resto) < 4 or len(resto) % 4 != 0:
        raise InvalidInput(
            f"Uso: {_cmd()} diafragma no-aplica  O  ab1 br1 sn1 st1 ab2 br2 sn2 st2 ...\n"
            "  ab=abertura, br=area bruta. sn,st=seccion neta y total (0 0 si no aplica criterio 2)."
        )
    datos = []
    for i in range(0, len(resto), 4):
        ab = _parse_float(resto[i], f"ab{i//4+1}")
        br = _parse_float(resto[i + 1], f"br{i//4+1}")
        sn = _parse_float(resto[i + 2], f"sn{i//4+1}")
        st = _parse_float(resto[i + 3], f"st{i//4+1}")
        if st == 0:
            sn, st = None, None
        datos.append((ab, br, sn, st))
    resultados = _V().verificar_diafragma_todos(datos)
    filas = []
    for i, r in enumerate(resultados):
        ab, br, sn, st = datos[i]
        pct_sec = r.get("pct_seccion")
        filas.append(
            {
                "Piso": r["piso"],
                "ab": round(ab, 4),
                "br": round(br, 4),
                "sn": round(sn, 4) if sn is not None else "-",
                "st": round(st, 4) if st is not None else "-",
                "%Abertura": r["pct_abertura"],
                "%Seccion": pct_sec if pct_sec is not None else "-",
                "Irregular": "Si" if r["existe"] else "No",
            }
        )
    existe_alguna = any(r["existe"] for r in resultados)
    ip = 0.85 if existe_alguna else 1.0
    path = _get_project_path()
    datos_guardar = [[d[0], d[1], d[2], d[3]] for d in datos]
    if edit_id:
        actualizar_analisis(path, edit_id, "diafragma", sentido, datos_guardar, ip, "Ip", filas, store_name=_store())
        msg_guardado = ""
    else:
        aid = guardar_analisis(path, "diafragma", sentido, datos_guardar, ip, "Ip", filas, store_name=_store())
        msg_guardado = "\n" + ok(f"Guardado (id: {aid})")
    lineas = [
        heading(f"Discontinuidad del diafragma ({_current_config().tabla_planta})\n"),
        dim(_diafragma_criterio_txt()),
        format_table(filas),
        "",
        arrow("Factor Ip a usar: ") + str(ip),
    ]
    return "\n".join(lineas) + msg_guardado
