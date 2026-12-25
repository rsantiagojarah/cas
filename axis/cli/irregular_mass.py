"""Irregular mass: responsabilidad extraída del módulo handlers_irregular."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.cli.colors import heading, arrow, ok, dim
from axis.cli.tables import format_table
from axis.sismico.irregularidades_persistencia import guardar_analisis, actualizar_analisis
from axis.sismico.irregularidades_etabs import obtener_masa_etabs
from axis.cli.irregular_context import _V, _cmd, _current_config, _extraer_sentido, _get_project_path, _parse_float, _store
from axis.cli.irregular_input import _no_aplica_generico


def _cmd_masa(args: list[str], edit_id: str | None = None) -> str:
    sentido, resto = _extraer_sentido(args)
    hay_sotano = False
    if resto and resto[0].lower() in ("sotano", "con-sotano", "sótano"):
        hay_sotano = True
        resto = resto[1:]
    elif resto and resto[0].lower() in ("no-sotano", "sin-sotano"):
        hay_sotano = False
        resto = resto[1:]
    if len(resto) == 1 and resto[0].lower() in ("no-aplica", "no_aplica"):
        return _no_aplica_generico("masa", sentido, "Ia", 1.0, edit_id)
    if len(resto) == 1 and resto[0].lower() == "etabs":
        datos_etabs = obtener_masa_etabs(sentido)
        if datos_etabs is None or not datos_etabs.get("ps"):
            raise InvalidInput("No se pudieron obtener pesos desde ETABS (Mass Summary by Story).")
        resto = [str(p) for p in datos_etabs["ps"]]
    if len(resto) < 2:
        raise InvalidInput(f"Uso: {_cmd()} masa X|Y [sotano|no-sotano] no-aplica | etabs | P1 P2 P3 ... Pn")
    ps = [_parse_float(a, f"P{i+1}") for i, a in enumerate(resto)]
    resultados = _V().verificar_masa_todos(ps, hay_sotano=hay_sotano)
    filas = [
        {
            "Piso": r["piso"],
            "Peso": r["peso"],
            "Ratio": r["ratio"] or "-",
            "Irregular": "No aplica" if not r.get("aplica", True) else ("Si" if r["existe"] else "No"),
        }
        for r in resultados
    ]
    existe_alguna = any(r["existe"] for r in resultados)
    ia = 0.90 if existe_alguna else 1.0
    path = _get_project_path()
    metadata = {"hay_sotano": hay_sotano}
    if edit_id:
        actualizar_analisis(path, edit_id, "masa", sentido, ps, ia, "Ia", filas, metadata=metadata, store_name=_store())
        msg_guardado = ""
    else:
        aid = guardar_analisis(path, "masa", sentido, ps, ia, "Ia", filas, metadata=metadata, store_name=_store())
        msg_guardado = "\n" + ok(f"Guardado (id: {aid})")
    nota_sotano = dim(f"Con sótano: criterio no aplica en primer piso ({_current_config().tabla_altura}).\n") if hay_sotano else ""
    lineas = [
        heading(f"Irregularidad de masa o peso ({_current_config().tabla_altura}) - Sentido {sentido}\n"),
        nota_sotano,
        format_table(filas),
        "",
        arrow("Factor Ia a usar: ") + str(ia),
    ]
    return "\n".join(lineas) + msg_guardado


def _cmd_geometrica_vertical(args: list[str], edit_id: str | None = None) -> str:
    sentido, resto = _extraer_sentido(args)
    if len(resto) == 1 and resto[0].lower() in ("no-aplica", "no_aplica"):
        return _no_aplica_generico("geometrica-vertical", sentido, "Ia", 1.0, edit_id)
    if len(resto) < 2:
        raise InvalidInput(f"Uso: {_cmd()} geometrica-vertical X|Y no-aplica  O  X|Y D1 D2 D3 ... Dn")
    ds = [_parse_float(a, f"D{i+1}") for i, a in enumerate(resto)]
    resultados = _V().verificar_geometrica_vertical_todos(ds)
    filas = [
        {
            "Piso": r["piso"],
            "Dim": r["dim"],
            "Ratio": r["ratio"] or "-",
            "Irregular": "No aplica" if not r.get("aplica", True) else ("Si" if r["existe"] else "No"),
        }
        for r in resultados
    ]
    existe_alguna = any(r["existe"] for r in resultados)
    ia = 0.90 if existe_alguna else 1.0
    path = _get_project_path()
    if edit_id:
        actualizar_analisis(path, edit_id, "geometrica-vertical", sentido, ds, ia, "Ia", filas, store_name=_store())
        msg_guardado = ""
    else:
        aid = guardar_analisis(path, "geometrica-vertical", sentido, ds, ia, "Ia", filas, store_name=_store())
        msg_guardado = "\n" + ok(f"Guardado (id: {aid})")
    lineas = [
        heading(f"Irregularidad geometrica vertical ({_current_config().tabla_altura}) - Sentido {sentido}\n"),
        format_table(filas),
        "",
        arrow("Factor Ia a usar: ") + str(ia),
    ]
    return "\n".join(lineas) + msg_guardado
