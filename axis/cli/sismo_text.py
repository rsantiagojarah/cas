"""Sismo text: responsabilidad extraída del módulo sismo_handlers."""

from __future__ import annotations
from axis.cli.tables import format_table
from axis.cli.colors import heading, dim
from axis.sismico.tables_e030 import obtener_distorsion_maxima
import re


def _sismo_help() -> str:
    return (
        "Analisis sismico E.030 (un sentido X o Y):\n"
        "  cas sismo <sentido> Z U perfil R Ia Ip Material [nombre_guardar]\n\n"
        "8 parametros obligatorios: sentido=X|Y, Z=1-4, U=A-D, perfil=S0-S4, R=8|7|6|3, Ia, Ip, Material\n"
        "Opcional 9º parametro 'nombre_guardar': guarda en results/ Markdown (.md) y Word (.docx).\n\n"
        "Material: concreto|acero|albañileria. Ej: cas sismo X 3 C S2 8 1 1 concreto\n\n"
        "Atajo rapido (calcula Ia/Ip por codigos):\n"
        "  cas sismo rapido <sentido> Z U perfil R Material <cod_altura> <cod_planta> [nombre_guardar]\n"
        "  Ej: cas sismo rapido X 3 C S2 8 concreto rb,masa tors\n\n"
        "Irregularidades:\n"
        "  cas sismo irregularidades               (muestra tablas de codigos)\n"
        "  cas sismo irregularidades calcular <cod_altura> <cod_planta>\n\n"
        "Otros: cas sismo results | cas sismo separacion <h> [da db]"
    )


_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def _strip_ansi(text: str) -> str:
    """Elimina códigos ANSI de color para generar Markdown limpio (sin ESC)."""
    return _ANSI_RE.sub("", text)


def _paso_a_markdown(bloque: str) -> str:
    """
    Convierte el texto CLI de un paso (incluye encabezado y tablas ASCII, con colores)
    en una seccion Markdown sin códigos ANSI:
    - Primera linea -> titulo '## ...'
    - Resto -> bloque de codigo ```text``` para respetar alineacion.
    """
    limpio = _strip_ansi(bloque)
    lineas = limpio.splitlines()
    if not lineas:
        return ""
    titulo = lineas[0].strip()
    cuerpo = "\n".join(lineas[1:]).strip("\n")
    if not cuerpo:
        return f"## {titulo}\n"
    return f"## {titulo}\n\n```text\n{cuerpo}\n```\n"


def _construir_salida_pasos(
    result: dict, sentido: str, zona: int, perfil: str, categoria: str, r0: float, ia: float, ip: float, material: str
) -> tuple[list[str], list[str]]:
    """Construye listas salidas y md_partes desde el dict de ejecutar_analisis_sismico."""
    from axis.sismico.salida_pasos import (
        paso1_zona,
        paso2_perfil_desc,
        paso3_perfil_stptl,
        paso4_categoria_c_spectrum,
        paso6_sistema,
        paso7_irregularidad,
        paso8_coeficiente_r,
        paso9_periodo,
        paso10_masa,
        paso11_peso,
        paso12_estatico,
        paso12_dinamico,
        paso13_espectro,
        paso14_cortante_minima,
        paso16_distorsion,
    )

    z, u = result["z"], result["u"]
    filas_ct, filas_espectro = result["filas_ct"], result["filas_espectro"]
    s_val, tp, tl = result["s_val"], result["tp"], result["tl"]
    sep = "\n\n" + dim("-" * 50) + "\n\n"
    salidas = [heading(f"ANALISIS SISMICO E.030 - SENTIDO {sentido}\n") + dim("=" * 50) + "\n"]
    md_partes = [f"# ANALISIS SISMICO E.030 - SENTIDO {sentido}\n"]
    for paso_fn, *paso_args in [
        (paso1_zona, zona, z),
        (paso2_perfil_desc, perfil),
        (paso3_perfil_stptl, zona, perfil, s_val, tp, tl),
        (paso4_categoria_c_spectrum, categoria, u, filas_ct),
        (paso6_sistema, r0),
        (paso7_irregularidad, ia, ip),
        (paso8_coeficiente_r, r0, ia, ip, result["r"]),
        (paso9_periodo, sentido, result["periodo"], result["tbl_per"], result["tbl_modal"]),
        (paso10_masa, sentido, result["tbl_masa"], result["cumple_masa"]),
        (paso11_peso, result["df_peso"]),
        (paso12_estatico, sentido, result["tbl_est"]),
        (paso12_dinamico, sentido, result["tbl_din"]),
        (paso13_espectro, z, u, s_val, result["r"], filas_espectro),
    ]:
        txt = paso_fn(*paso_args)
        salidas.append(sep + txt if len(salidas) > 1 else txt)
        md_partes.append(_paso_a_markdown(txt))
    datos_cort = result["datos_cort"]
    tbl_base = datos_cort.get("tabla") if datos_cort else None
    p14 = paso14_cortante_minima(sentido, datos_cort, tbl_base)
    salidas.append(sep + p14)
    md_partes.append(_paso_a_markdown(p14))
    cl = result["cl"]
    from axis.sismico.sistema_salida import paso15_sistema

    p15 = paso15_sistema(cl, sentido, result.get("verificacion_sistema"))
    salidas.append(sep + p15)
    md_partes.append(_paso_a_markdown(p15))
    dr = result["dr"]
    tbl_d = (dr["tabla_x"] if sentido == "X" else dr.get("tabla_y")) if dr else None
    tbl_v = (dr["tabla_verificacion_x"] if sentido == "X" else dr.get("tabla_verificacion_y")) if dr else None
    cumple_d = (dr["cumple_x"] if sentido == "X" else dr["cumple_y"]) if dr else False
    p16 = paso16_distorsion(sentido, material, obtener_distorsion_maxima(material), result["r"], tbl_d, tbl_v, cumple_d)
    salidas.append(sep + p16)
    md_partes.append(_paso_a_markdown(p16))
    salidas.append(sep + dim("Resultados: ") + "%s/results/" % result["path"])
    return salidas, md_partes


def _resumen_factores(factores: dict) -> str:
    ia, ip = float(factores["ia"]), float(factores["ip"])
    det_alt = factores["altura"]["detalles"]
    det_pla = factores["planta"]["detalles"]
    salidas = [
        heading("Factores de irregularidad E.030"),
        "",
        f"Ia (altura) = {ia:.2f}",
        f"Ip (planta) = {ip:.2f}",
        "",
        "Detalle altura:",
    ]
    if det_alt:
        salidas.append(format_table([{"Codigo": d["codigo"], "Descripcion": d["nombre"], "Ia": d["factor"]} for d in det_alt]))
    else:
        salidas.append("Sin irregularidades en altura (Ia = 1.00).")
    salidas.append("")
    salidas.append("Detalle planta:")
    if det_pla:
        salidas.append(format_table([{"Codigo": d["codigo"], "Descripcion": d["nombre"], "Ip": d["factor"]} for d in det_pla]))
    else:
        salidas.append("Sin irregularidades en planta (Ip = 1.00).")
    return "\n".join(salidas)
