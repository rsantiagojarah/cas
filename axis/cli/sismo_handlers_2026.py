"""Sismo handlers 2026: responsabilidad extraída del módulo sismo_handlers_2026."""

from __future__ import annotations
from pathlib import Path
from axis.core.exceptions import InvalidInput
from axis.cli.colors import dim, ok
from axis.cli.sismo_crud_2026 import cmd_sismo_delete, cmd_sismo_edit, cmd_sismo_list, cmd_sismo_report, cmd_sismo_show
from axis.sismico.sismo_persistencia_2026 import actualizar_analisis_sismo, guardar_analisis_sismo
from axis.sismico.flujo_sismo_2026 import ejecutar_analisis_sismico
from axis.sismico.irregularidades_e030_2026 import calcular_factores_irregularidad
from axis.data.etabs_source import EtabsSource
from axis.cli.sismo_factors_2026 import handle_sismo_irregularidades
from axis.cli.sismo_separation_2026 import handle_sismo_results, handle_sismo_separacion
from axis.cli.sismo_spectrum_2026 import handle_sismo_exportar_sa as _exportar_sa
from axis.cli.file_picker import seleccionar_ruta_guardado
from axis.cli.sismo_text_2026 import _construir_salida_pasos, _resumen_factores, _sismo_help_2026, _strip_ansi
from axis.cli.sismo_context_2026 import MATERIAL_MAP, R0_VALIDOS, _get_project_path


def handle_sismo_2026(args: list[str]) -> str:
    """cas sismo <sentido> Z U perfil R Ia Ip Material [nombre_guardar] | results | report | separacion"""
    if not args:
        return _sismo_help_2026()
    sub = args[0].lower()
    if sub == "estaticos":
        from axis.cli.sismo_estaticos import handle_sismo_estaticos

        help_requested = len(args) == 1 or args[1].lower() == "help" or any(arg in ("-h", "--help") for arg in args)
        return handle_sismo_estaticos(args[1:], None if help_requested else _get_project_path())
    if sub == "results":
        return handle_sismo_results(args[1:])
    if sub == "separacion":
        return handle_sismo_separacion(args[1:])
    if sub in ("irregularidades", "irreg"):
        return handle_sismo_irregularidades(args[1:])
    if sub in ("rapido", "fast"):
        return handle_sismo_rapido(args[1:])
    if sub in ("help", "-h", "--help"):
        return _sismo_help_2026()
    if sub == "list":
        return cmd_sismo_list(_get_project_path(), args[1:])
    if sub == "show":
        return cmd_sismo_show(_get_project_path(), args[1:])
    if sub == "delete":
        return cmd_sismo_delete(_get_project_path(), args[1:])
    if sub == "edit":
        return cmd_sismo_edit(
            _get_project_path(),
            args[1:],
            handle_sismo_calcular,
            handle_sismo_rapido,
        )
    if sub == "report":
        return cmd_sismo_report(_get_project_path(), args[1:])
    if len(args) >= 8:
        if len(args) == 8 and args[7].strip().lower() == "sa":
            return handle_sismo_exportar_sa(args)
        return handle_sismo_calcular(args)
    return _sismo_help_2026()


def _registrar_analisis_2026(
    path: Path,
    parametros: dict,
    md_partes: list[str],
    salidas: list[str],
    edit_id: str | None,
) -> str:
    texto = _strip_ansi("\n".join(salidas))
    if edit_id:
        if actualizar_analisis_sismo(path, edit_id, parametros, md_partes, texto):
            return f"\n\n" + ok(f"Actualizado (id: {edit_id})")
        return f"\n\n" + dim(f"No se pudo actualizar id '{edit_id}'.")
    aid = guardar_analisis_sismo(path, parametros, md_partes, texto)
    return f"\n\n" + ok(f"Guardado (id: {aid})")


def _separar_base(args):
    if "--base" not in args:
        return args, None
    i = args.index("--base")
    if args.count("--base") != 1 or i + 1 >= len(args) or not args[i+1].strip() or args[i+1].startswith("--"):
        raise InvalidInput("Use --base <nivel de apoyo> una sola vez.")
    return args[:i] + args[i+2:], args[i+1].strip()


def handle_sismo_calcular(
    args: list[str],
    edit_id: str | None = None,
    parametros_extra: dict | None = None,
) -> str:
    """Flujo E.030: orquestación en flujo_sismo, presentación aquí."""
    from axis.data.etabs_table_reader import clear_table_cache

    args, base = _separar_base(args)
    clear_table_cache()
    if len(args) < 8:
        raise InvalidInput(
            "8 args obligatorios: sentido Z U perfil R Ia Ip Material "
            "(+ opcional 9º nombre_guardar). Ej: cas sismo X 3 C S2 8 1 1 concreto"
        )
    sentido = args[0].strip().upper()
    if sentido not in ("X", "Y"):
        raise InvalidInput("Sentido debe ser X o Y.")
    try:
        zona = int(args[1])
    except ValueError:
        raise InvalidInput("Z debe ser 1, 2, 3 o 4.")
    categoria = args[2].strip().upper()
    perfil = args[3].strip().lower()
    try:
        r0, ia, ip = float(args[4]), float(args[5]), float(args[6])
    except ValueError:
        raise InvalidInput("R, Ia, Ip deben ser numeros.")
    if r0 not in R0_VALIDOS:
        raise InvalidInput("R debe ser 8, 7, 6, 5, 4, 3.5 o 3.")
    mat_in = args[7].strip().lower()
    material = MATERIAL_MAP.get(mat_in, mat_in)
    if material not in MATERIAL_MAP.values():
        raise InvalidInput("Material: concreto, acero, albañileria, madera o emdl.")
    save_name = args[8].strip() if len(args) > 8 else ""
    path = _get_project_path()
    source = EtabsSource(base=base) if base else EtabsSource()
    result = ejecutar_analisis_sismico(source, sentido, zona, categoria, perfil, r0, ia, ip, material, path, log=False)
    if abs(ia - 1.0) > 1e-6 or abs(ip - 1.0) > 1e-6:
        result.setdefault("advertencias", []).append(
            "Con Ia/Ip ingresados manualmente no se puede verificar si la irregularidad es extrema o restringida por categoria/zona."
        )
    salidas, md_partes = _construir_salida_pasos(result, sentido, zona, perfil, categoria, r0, ia, ip, material)
    resultado = "\n".join(salidas)
    parametros = {
        "modo": "manual",
        "base": base,
        "nivel_base": (result.get("cl") or {}).get("nivel_base"),
        "sentido": sentido,
        "zona": zona,
        "categoria": categoria,
        "perfil": perfil,
        "r0": r0,
        "ia": ia,
        "ip": ip,
        "material": material,
        "nombre": save_name,
    }
    if parametros_extra:
        parametros.update(parametros_extra)
    if result.get("model_context"):
        parametros["modelo_etabs"] = result["model_context"]
    if result.get("datos_cort"):
        parametros["cortante_minimo"] = {key: value for key, value in result["datos_cort"].items() if key != "tabla"}
    resultado += _registrar_analisis_2026(path, parametros, md_partes, salidas, edit_id)
    if save_name:
        from axis.reportes.docx_sismo import generar_docx_sismo

        nombre_limpio = "".join(c for c in save_name if c.isalnum() or c in ("-", "_")).strip() or "analisis"
        base = f"sismo_analisis_2026_{sentido}_{nombre_limpio}"
        try:
            results_dir = Path(path) / "results"
            results_dir.mkdir(parents=True, exist_ok=True)
            (results_dir / (base + ".md")).write_text("\n".join(md_partes), encoding="utf-8")
            docx_ok = generar_docx_sismo(md_partes, str(results_dir / (base + ".docx")))
            msg = f"Archivos en results/: '{base}.md'" + (f", '{base}.docx'" if docx_ok else "")
            resultado += "\n\n" + dim(msg)
        except Exception as e:  # pragma: no cover
            resultado += "\n\n" + dim(f"No se pudo guardar archivos: {e}")
    return resultado


def handle_sismo_rapido(args: list[str], edit_id: str | None = None) -> str:
    """
    cas sismo rapido <sentido> Z U perfil R Material <cod_altura> <cod_planta> [nombre_guardar]
    Convierte codigos E.030 en Ia/Ip y ejecuta el flujo normal.
    """
    if len(args) < 8:
        raise InvalidInput("Uso: cas sismo rapido <sentido> Z U perfil R Material <cod_altura> <cod_planta> [nombre_guardar]")
    args, base = _separar_base(args)
    if len(args) < 8:
        raise InvalidInput("Faltan parametros de sismo rapido.")
    sentido, z, u, perfil, r = args[0], args[1], args[2], args[3], args[4]
    material, cod_altura, cod_planta = args[5], args[6], args[7]
    nombre = args[8] if len(args) > 8 else ""
    try:
        factores = calcular_factores_irregularidad(cod_altura, cod_planta)
    except ValueError as e:
        raise InvalidInput(str(e))
    advertencias: list[str] = []
    if factores.get("tiene_extrema"):
        advertencias.append("Se detecto al menos una irregularidad extrema.")
        cat = str(u).strip().upper()
        zona = str(z).strip()
        if (cat == "A" and zona in {"2", "3", "4"}) or (cat == "B" and zona in {"2", "3", "4"}) or (cat == "C" and zona in {"3", "4"}):
            advertencias.append("La irregularidad extrema no esta permitida para esa categoria y zona.")
        elif cat == "C" and zona == "2":
            advertencias.append("Categoria C en zona 2: la excepcion por altura no puede verificarse con la entrada actual.")
    ia_txt = f"{float(factores['ia']):g}"
    ip_txt = f"{float(factores['ip']):g}"
    normales = [sentido, z, u, perfil, r, ia_txt, ip_txt, material]
    if nombre:
        normales.append(nombre)
    if base:
        normales.extend(["--base", base])
    cab = _resumen_factores(factores)
    if advertencias:
        cab += "\n\n" + "\n".join(f"ADVERTENCIA: {msg}" for msg in advertencias)
    resultado = handle_sismo_calcular(
        normales,
        edit_id=edit_id,
        parametros_extra={
            "modo": "rapido",
            "cod_altura": cod_altura,
            "cod_planta": cod_planta,
        },
    )
    return cab + "\n\n" + resultado


def handle_sismo_exportar_sa(args: list[str]) -> str:
    return _exportar_sa(args, selector=seleccionar_ruta_guardado)
