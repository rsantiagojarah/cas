"""Irregular rigidity: responsabilidad extraída del módulo handlers_irregular."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.cli.colors import heading, arrow, ok, dim
from axis.cli.tables import format_table
from axis.sismico.irregularidades_persistencia import guardar_analisis, actualizar_analisis
from axis.sismico.irregularidades_etabs import obtener_rigidez_cortante_etabs
from axis.cli.irregular_context import _V, _cmd, _current_config, _extraer_sentido, _get_project_path, _parse_float, _store
from axis.cli.irregular_areas import resistencia_por_areas
from axis.cli.irregular_context import CFG_2026
from axis.cli.irregular_input import _no_aplica_generico


def _cmd_rigidez(args: list[str], edit_id: str | None = None) -> str:
    sentido, resto = _extraer_sentido(args)
    if len(resto) == 1 and resto[0].lower() in ("no-aplica", "no_aplica"):
        return _no_aplica_generico("rigidez", sentido, "Ia", 1.0, edit_id)
    if len(resto) == 1 and resto[0].lower() == "etabs":
        datos_etabs = obtener_rigidez_cortante_etabs(sentido)
        if datos_etabs is None or not datos_etabs.get("ks"):
            raise InvalidInput("No se pudieron obtener rigideces desde ETABS (Story Stiffness).")
        ks = datos_etabs["ks"]
        resto = [str(k) for k in ks]
    if len(resto) < 2:
        raise InvalidInput(f"Uso: {_cmd()} rigidez X|Y no-aplica | etabs | k1 k2 k3 ... kn")
    ks = [_parse_float(a, f"k{i+1}") for i, a in enumerate(resto)]
    resultados = _V().verificar_rigidez_unificado(ks)

    def _fmt1(x):
        if x is None:
            return x
        try:
            return f"{float(x):.1f}"
        except (TypeError, ValueError):
            return x

    filas = []
    for r in resultados:
        prom3 = _fmt1(r["ratio_prom3"]) if r["ratio_prom3"] is not None else "-"
        ratio_sup = _fmt1(r["ratio_sup"]) if r["ratio_sup"] is not None else "-"
        k_sup_display = "-" if r["clasificacion"] == "N/A" else _fmt1(r["k_sup"])
        filas.append(
            {
                "Piso": r["piso"],
                "k_i": _fmt1(r["k_i"]),
                "k_sup": k_sup_display,
                "k_i/k_sup": ratio_sup,
                "k_i/prom3": prom3,
                "Clasificacion": r["clasificacion"],
                "Ia": r["Ia"],
            }
        )
    ia_edificio = min(r["Ia"] for r in resultados)
    path = _get_project_path()
    if edit_id:
        actualizar_analisis(path, edit_id, "rigidez", sentido, ks, ia_edificio, "Ia", filas, store_name=_store())
        msg_guardado = ""
    else:
        aid = guardar_analisis(path, "rigidez", sentido, ks, ia_edificio, "Ia", filas, store_name=_store())
        msg_guardado = "\n" + ok(f"Guardado (id: {aid})")
    lineas = [
        heading(f"Rigidez - Piso blando / Extrema ({_current_config().tabla_altura}) - Sentido {sentido}\n"),
        dim("Rigideces de abajo a arriba: ") + ", ".join(f"{k:.1f}" for k in ks),
        "",
        format_table(filas, decimal_places=1),
        "",
        arrow("Factor Ia a usar (el mas desfavorable): ") + str(ia_edificio),
    ]
    return "\n".join(lineas) + msg_guardado


def _cmd_resistencia(args: list[str], edit_id: str | None = None) -> str:
    sentido, resto = _extraer_sentido(args)
    if len(resto) == 1 and resto[0].lower() in ("no-aplica", "no_aplica"):
        return _no_aplica_generico("resistencia", sentido, "Ia", 1.0, edit_id)
    if len(resto) == 1 and resto[0].lower() == "etabs":
        if _current_config() is CFG_2026:
            return resistencia_por_areas(_get_project_path(), sentido, edit_id, _store())
        datos_etabs = obtener_rigidez_cortante_etabs(sentido)
        if datos_etabs is None or not datos_etabs.get("vs"):
            raise InvalidInput("No se pudieron obtener cortantes desde ETABS (Story Stiffness/Forces).")
        vs_raw = datos_etabs["vs"]
        resto = [str(v) for v in vs_raw]
    if len(resto) < 2:
        raise InvalidInput(f"Uso: {_cmd()} resistencia X|Y no-aplica | etabs | V1 V2 V3 ... Vn")
    vs = [_parse_float(a, f"V{i+1}") for i, a in enumerate(resto)]
    resultados = _V().verificar_resistencia_unificado(vs)

    def _fmt1(x):
        if x is None:
            return x
        try:
            return f"{float(x):.1f}"
        except (TypeError, ValueError):
            return x

    filas = []
    for r in resultados:
        ratio_display = _fmt1(r["ratio"]) if r["ratio"] is not None else "-"
        v_sup_display = "-" if r["clasificacion"] == "N/A" else _fmt1(r["V_res_sup"])
        filas.append(
            {
                "Piso": r["piso"],
                "V_res_i": _fmt1(r["V_res_i"]),
                "V_res_sup": v_sup_display,
                "V_i/V_sup": ratio_display,
                "Clasificacion": r["clasificacion"],
                "Ia": r["Ia"],
            }
        )
    ia_edificio = min(r["Ia"] for r in resultados)
    path = _get_project_path()
    if edit_id:
        actualizar_analisis(path, edit_id, "resistencia", sentido, vs, ia_edificio, "Ia", filas, store_name=_store())
        msg_guardado = ""
    else:
        aid = guardar_analisis(path, "resistencia", sentido, vs, ia_edificio, "Ia", filas, store_name=_store())
        msg_guardado = "\n" + ok(f"Guardado (id: {aid})")
    lineas = [
        heading(f"Resistencia - Piso debil / Extrema ({_current_config().tabla_altura}) - Sentido {sentido}\n"),
        dim("Resistencias de abajo a arriba: ") + ", ".join(f"{v:.1f}" for v in vs),
        "",
        format_table(filas, decimal_places=1),
        "",
        arrow("Factor Ia a usar (el mas desfavorable): ") + str(ia_edificio),
    ]
    return "\n".join(lineas) + msg_guardado
