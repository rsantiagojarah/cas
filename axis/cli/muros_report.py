"""Informe de resultados ya evaluados: sin redimensionar acero ni recalcular estados."""

from ast import literal_eval
from axis.cli.tables import format_table


def _section(title, rows):
    lines = ["", "=" * 70, title, "=" * 70]
    if rows:
        lines.append(format_table(rows, columns=list(rows[0])))
    else:
        lines.append("Sin datos para verificar.")
    return lines


def _yes(value):
    return "CUMPLE" if value is True else ("NO CUMPLE" if value is False else "SIN VERIFICAR")


def _detail(story):
    detail = story.get("borde_detalle") or {}
    if isinstance(detail, str):
        try:
            detail = literal_eval(detail)
        except (ValueError, SyntaxError):
            return {}
    return detail


def render_multi(result, floors, wall_def=None, **kwargs):
    definition = wall_def or {}
    rows = result.get("pisos", [])
    name = result["nombre"]
    state = result.get("estado_diseno", _yes(result.get("diseno_ok")))
    lines = [
        "=" * 70,
        f"  DISENO MULTIPISO: {name}   ->   {state}",
        "=" * 70,
        f"Geometría rectangular: lm={result['lm']:g} cm; t={result['t']:g} cm",
        "P<0: compresión ETABS; P>0: tracción. M2/M3 conservan sus signos locales.",
    ]
    for note in result.get("pm_diagnosticos", []):
        lines.append(f"SIN VERIFICAR: {note}")
    transform = result.get("transformacion_diagrama")
    if transform is not None:
        lines.append(f"Referencia del diagrama confirmada: {transform}")
    demands = []
    for demand in result.get("pm_resultados", []):
        ratio = demand.get("Ratio")
        demands.append(
            {
                "Piso": demand["Story"],
                "Extremo": demand.get("Location", ""),
                "Combinación": demand["Output Case"],
                "Paso": demand.get("Step Type", ""),
                "P ETABS (tf)": demand["P"],
                "M2 ETABS (tf·m)": demand["M2"],
                "M3 ETABS (tf·m)": demand["M3"],
                "D/C 3D": f"{ratio:.4f}" if ratio is not None else "--",
                "Estado": demand["Estado"],
                "Detalle": demand.get("diagnostico", ""),
            }
        )
    lines += _section("TABLA 2: INTERACCIÓN P-M2-M3 POR COMBINACIÓN Y EXTREMO", demands)
    summary = []
    for story in rows:
        summary.append(
            {
                "Piso": story["piso"],
                "Geometría": _yes(story.get("geometry_ok")),
                "Flexión": _yes(story.get("flexion_ok")) if story.get("flexion_evaluada") else "SIN VERIFICAR",
                "Corte": _yes(story.get("corte_ok")),
                "Límite Vn": _yes(story.get("vn_limit_ok")),
                "Agrietamiento": _yes(story.get("cracking_ok")),
                "Junta": _yes(story.get("junta_ok")),
                "Borde evaluado": _yes(story.get("borde_evaluado")),
                "Diseño": _yes(story.get("diseno_ok")),
            }
        )
    lines += _section("RESUMEN POR PISO: ESTADOS DEL RESULTADO GUARDADO", summary)
    shear = [
        {
            "Piso": s["piso"],
            "Vu análisis (tf)": s["Vu_orig"] / 1000,
            "Vu capacidad (tf)": s["Vu_cap"] / 1000,
            "Vc (tf)": s["Vc"] / 1000,
            "Vs (tf)": s["Vs"] / 1000,
            "φVn (tf)": s["phi_Vn"] / 1000,
            "Corte": _yes(s.get("corte_ok")),
            "Límite Vn": _yes(s.get("vn_limit_ok")),
        }
        for s in rows
    ]
    lines += _section("TABLA 5: CORTE", shear)
    reinforcement = [
        {
            "Piso": s["piso"],
            "ρh adoptado": s["rho_h"],
            "ρv adoptado": s["rho_v"],
            "Av junta (cm²)": s.get("Av_joint"),
            "φVn junta (tf)": (s.get("phi_Vn_joint") or 0) / 1000,
        }
        for s in rows
    ]
    lines += _section("ACERO ADOPTADO Y JUNTA", reinforcement)
    borders = []
    raw = {int(f["piso"]): f for f in floors}
    for story in rows:
        detail = _detail(story)
        borders.append(
            {
                "Piso": story["piso"],
                "Método": story.get("borde_metodo"),
                "σ compresión (kgf/cm²)": detail.get("sigma_max", "--"),
                "c proporcionado (cm)": raw.get(int(story["piso"]), {}).get("c") or "SIN DATOS",
                "Requiere borde": story.get("borde_requiere_piso", story.get("borde_requiere")),
                "Longitud (cm)": story.get("largo_borde") or detail.get("largo_borde") or "SIN DATOS",
            }
        )
    lines += _section("ELEMENTOS DE BORDE: c SE OBTIENE POR COMPATIBILIDAD", borders)
    thickness = []
    for story in rows:
        original = raw.get(int(story["piso"]), {})
        thickness.append(
            {
                "Piso": story["piso"],
                "hm/25 (cm)": float(original.get("hm", 0)) / 25,
                "t (cm)": result["t"],
                "Verificación": _yes(story.get("geometry_ok")),
                "φPn auxiliar (tf)": (story.get("phi_Pn_compresion") or 0) / 1000,
                "Compresión centrada": _yes(story.get("compresion_ok")),
            }
        )
    lines += _section("ESPESOR Y COMPRESIÓN CENTRADA", thickness)
    return "\n\n".join(lines)
