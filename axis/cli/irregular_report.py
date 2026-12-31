"""Irregular report: responsabilidad extraída del módulo handlers_irregular."""

from __future__ import annotations
import re
from axis.cli.colors import heading, arrow, dim
from axis.cli.tables import format_table
from axis.sismico.irregularidades_persistencia import listar_analisis
from axis.cli.irregular_context import CFG_2026, _current_config, _get_project_path, _store

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def _strip_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text)


def _paso_a_markdown(bloque: str) -> str:
    limpio = _strip_ansi(bloque)
    lineas = limpio.splitlines()
    if not lineas:
        return ""
    titulo = lineas[0].strip()
    cuerpo = "\n".join(lineas[1:]).strip("\n")
    if not cuerpo:
        return f"## {titulo}\n"
    return f"## {titulo}\n\n```text\n{cuerpo}\n```\n"


TIPOS_SIN_SENTIDO = frozenset({"esquinas-entrantes", "diafragma", "sistemas-no-paralelos", "discontinuidad"})


def _orden_analisis(a: dict) -> tuple:
    orden_tipo = {
        "rigidez": 1,
        "resistencia": 2,
        "masa": 3,
        "geometrica-vertical": 4,
        "discontinuidad": 5,
        "torsional": 6,
        "esquinas-entrantes": 7,
        "diafragma": 8,
        "sistemas-no-paralelos": 9,
    }
    return (a.get("sentido", "X"), orden_tipo.get(a.get("tipo", ""), 99), a.get("tipo", ""))


def _cmd_report(args: list[str]) -> str:
    """
    Genera reporte consolidado de irregularidades en formato similar a sismo.
    Uso: {_cmd()} report [nombre]
    """
    from axis.reportes.docx_sismo import generar_docx_sismo

    path = _get_project_path()
    items = listar_analisis(path, store_name=_store())
    if not items:
        return "No hay analisis guardados para generar reporte."

    # Consolidar: por (tipo, sentido). Para tipos sin sentido, una sola entrada por tipo
    # y se prefiere el registro con sentido "-" (no aplica / sin direccion).
    ultimos: dict[tuple, dict] = {}
    for a in items:
        tipo = a.get("tipo", "")
        sentido = a.get("sentido", "")
        t_new = a.get("timestamp", "")
        if tipo in TIPOS_SIN_SENTIDO:
            key = (tipo,)
            existing = ultimos.get(key)
            if existing is None:
                ultimos[key] = a
            else:
                t_old = existing.get("timestamp", "")
                # Preferir sentido "-" (nuevo formato sin X/Y); si empate, el mas reciente
                if sentido == "-" and existing.get("sentido") != "-":
                    ultimos[key] = a
                elif (sentido == "-") == (existing.get("sentido") == "-") and t_new >= t_old:
                    ultimos[key] = a
        else:
            key = (tipo, sentido)
            t_old = ultimos.get(key, {}).get("timestamp", "")
            if key not in ultimos or t_new >= t_old:
                ultimos[key] = a
    analisis = sorted(ultimos.values(), key=_orden_analisis)

    sep = "\n\n" + dim("-" * 50) + "\n\n"
    titulo_rep = f"REPORTE DE IRREGULARIDADES {_current_config().norma_label}"
    salidas = [heading(f"{titulo_rep}\n") + dim("=" * 50) + "\n"]
    md_partes = [f"# {titulo_rep}\n"]

    pendientes = [a for a in analisis if a.get("factor") is None]
    resumen = [
        {
            "Tipo": a.get("tipo", ""),
            "Sentido": "-" if a.get("tipo") in TIPOS_SIN_SENTIDO else a.get("sentido", ""),
            "Factor": "Ia pendiente" if a in pendientes else f"{a.get('factor_tipo', '')}={a.get('factor', 1.0)}",
            "ID": a.get("id", ""),
            "Fecha": str(a.get("timestamp", ""))[:19],
        }
        for a in analisis
    ]
    txt_resumen = heading("Resumen de analisis incluidos\n") + format_table(resumen, decimal_places=1)
    salidas.append(txt_resumen)
    md_partes.append(_paso_a_markdown(txt_resumen))

    for a in analisis:
        tipo = str(a.get("tipo", "")).replace("-", " ").title()
        sentido = a.get("sentido", "")
        factor_tipo = a.get("factor_tipo", "Ia")
        factor = a.get("factor", 1.0)
        filas = a.get("filas", [])
        titulo_bloque = f"{tipo}\n" if a.get("tipo") in TIPOS_SIN_SENTIDO else f"{tipo} - Sentido {sentido}\n"
        bloque = heading(titulo_bloque) + arrow(f"Factor {factor_tipo}: ") + str(factor) + "\n\n" + format_table(filas, decimal_places=1)
        if a in pendientes:
            meta = a["metadata"]
            bloque = "\n".join([titulo_bloque, "Areas preliminares. Ia pendiente.", meta["modelo"],
                                 format_table(filas, decimal_places=4), *meta["avisos"]])
        salidas.append(sep + bloque)
        md_partes.append(_paso_a_markdown(bloque))

    factores_ia = [float(a.get("factor", 1.0)) for a in analisis if a.get("factor_tipo") == "Ia" and a not in pendientes]
    factores_ip = [float(a.get("factor", 1.0)) for a in analisis if a.get("factor_tipo") == "Ip"]
    ia_rep = min(factores_ia) if factores_ia else 1.0
    ip_rep = min(factores_ip) if factores_ip else 1.0
    bloque_fact = heading("Factores de irregularidad consolidados\n") + format_table(
        [{"Factor": "Ia (altura)", "Valor": "Pendiente" if pendientes else ia_rep},
         {"Factor": "Ip (planta)", "Valor": "Pendiente" if pendientes and not factores_ip else ip_rep}],
        decimal_places=2,
    )
    salidas.append(sep + bloque_fact)
    md_partes.append(_paso_a_markdown(bloque_fact))
    if _current_config() is CFG_2026 and not pendientes:
        bloque_sig = dim(
            f"Siguiente paso: cas sismo 2026 irregularidades calcular <cod_alt> <cod_planta>\n"
            f"  o cas sismo 2026 rapido <sentido> Z U perfil R Material <cod_alt> <cod_planta>\n"
            f"  (Ia consolidado={ia_rep:g}, Ip consolidado={ip_rep:g})"
        )
        salidas.append(sep + bloque_sig)
        md_partes.append(_paso_a_markdown(bloque_sig))

    nombre = args[0].strip() if args else "general"
    nombre_limpio = "".join(c for c in nombre if c.isalnum() or c in ("-", "_")).strip() or "general"
    suf = "_2026" if _current_config() is CFG_2026 else ""
    base = f"irregularidades_reporte{suf}_{nombre_limpio}"
    results_dir = path / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    md_path = results_dir / f"{base}.md"
    docx_path = results_dir / f"{base}.docx"

    try:
        md_path.write_text("\n".join(md_partes), encoding="utf-8")
        docx_ok = generar_docx_sismo(md_partes, str(docx_path))
        msg = f"Reporte guardado en results/: '{base}.md'" + (f", '{base}.docx'" if docx_ok else "")
        salidas.append(sep + dim(msg))
    except Exception as e:
        salidas.append(sep + dim(f"No se pudo guardar reporte: {e}"))

    return "\n".join(salidas)
