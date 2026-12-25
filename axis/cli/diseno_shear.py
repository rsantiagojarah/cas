"""Diseno shear: responsabilidad extraída del módulo handlers_diseno."""

from __future__ import annotations
from axis.core.exceptions import NoActiveProject, InvalidInput
from axis.core.project import get_active_project_path
from axis.core.database import read_csv, read_results_csv, write_results_csv
from axis.core.utils import to_float
from axis.engine.engine import run
from axis.cli.tables import format_table, CORTANTE_HEADER_MAP
from axis.cli.handlers import get_base_path
from axis.cli.handlers_vigas import ensure_vu_column
from axis.cli.diseno_common import FLUJO_CORTANTE_LOSA, FLUJO_CORTANTE_VIGA
from axis.cli.diseno_shear_display import _format_cortante_calc_pasos


def handle_cortante_calc(args: list[str]) -> str:
    """cas cortante calc <Vu> <b> <h> <fc> <fy> [rec] — vigas/columnas, sin proyecto."""
    if len(args) < 5:
        raise InvalidInput(
            "Uso: cas cortante calc <Vu> <b> <h> <fc> <fy> [rec]\n"
            "  Vu en Tn; fc, fy en kg/cm²; b, h, rec en cm (rec opcional, default 4 cm).\n"
            "  Mismo procedimiento E.060 para vigas y columnas."
        )
    vu = to_float(args[0])
    b, h = to_float(args[1]), to_float(args[2])
    fc, fy = to_float(args[3]), to_float(args[4])
    rec = to_float(args[5], default=4.0) if len(args) >= 6 else 4.0
    out = run("cortante", "calc", {"Vu": vu, "b": b, "h": h, "fc": fc, "fy": fy, "rec": rec})
    entrada = out.get("entrada", {})
    resultado = out.get("resultado", {})
    detalle = out.get("detalle", {})
    return _format_cortante_calc_pasos(entrada, detalle, resultado)


def handle_cortante_viga(args: list[str]) -> str:
    """cas cortante viga [viga|índice]: flujo viga+viga_cortante o vigas.csv; opcional filtrar por viga."""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    filtro_viga = args[0] if args else None
    viga_rows = read_csv(project_path, "viga")
    cortantes = read_csv(project_path, "viga_cortante")
    viga_rows_para_tabla = []
    if viga_rows and cortantes:
        for s in viga_rows:
            for k in ("fc", "b", "h", "rec"):
                if k not in s or s[k] == "":
                    raise InvalidInput(f"Viga incompleta en elements/viga.csv: falta {k}.")
        tiene_col_viga = "viga" in cortantes[0]
        una_sola_viga = len(viga_rows) == 1
        rows = []
        for beam in viga_rows:
            nom_viga = beam.get("nombre", "")
            for c in cortantes:
                if tiene_col_viga and c.get("viga", "") != nom_viga:
                    continue
                if not una_sola_viga and not tiene_col_viga:
                    continue
                rows.append(
                    {
                        **beam,
                        "nombre": c.get("nombre", "—"),
                        "Vu": c.get("Vu", ""),
                        "viga": nom_viga,
                    }
                )
        if rows:
            viga_rows_para_tabla = viga_rows
    if not viga_rows_para_tabla:
        rows = read_csv(project_path, "vigas")
        if not rows:
            raise InvalidInput(
                "Defina vigas con 'cas viga define' y 'cas viga cortante add', o use "
                "'cas add viga <nombre> <fc> <fy> <b> <h> <rec> <Mu> [Vu]'."
            )
        required = ("fc", "fy", "b", "h", "rec")
        for row in rows:
            missing = [k for k in required if k not in row or row[k] == ""]
            if missing:
                raise InvalidInput(f"Faltan columnas en vigas.csv: {missing}")
        ensure_vu_column(rows)
    result = run("cortante", "viga", {"vigas": rows})
    resultados = result.get("resultados", [])
    if filtro_viga and resultados:
        if "viga" in resultados[0]:
            if filtro_viga.isdigit():
                idx = int(filtro_viga)
                vigas_unicas = list(dict.fromkeys(r.get("viga", "") for r in resultados))
                if idx < 1 or idx > len(vigas_unicas):
                    raise InvalidInput(f"Índice {idx} inválido. Hay {len(vigas_unicas)} viga(s).")
                nombre_filtro = vigas_unicas[idx - 1]
            else:
                nombre_filtro = filtro_viga
            resultados = [r for r in resultados if r.get("viga", "") == nombre_filtro]
            if not resultados:
                raise InvalidInput(f"No hay cortantes para la viga '{nombre_filtro}'.")
            if viga_rows_para_tabla:
                viga_rows_para_tabla = [b for b in viga_rows_para_tabla if b.get("nombre", "") == nombre_filtro]
        else:
            if filtro_viga.isdigit():
                idx = int(filtro_viga)
                if idx < 1 or idx > len(resultados):
                    raise InvalidInput(f"Índice {idx} inválido. Hay {len(resultados)} viga(s).")
                resultados = [resultados[idx - 1]]
            else:
                resultados = [r for r in resultados if r.get("nombre", "") == filtro_viga]
            if not resultados:
                raise InvalidInput(f"No hay resultados para la viga '{filtro_viga}'.")
    out_path = write_results_csv(project_path, "cortante_viga.csv", result.get("resultados", []))
    for i, r in enumerate(resultados):
        r["N"] = str(i + 1)
    base_cols = [k for k in resultados[0].keys() if k != "N"] if resultados else []
    cols = (["N", "viga"] + [k for k in base_cols if k != "viga"]) if resultados and "viga" in resultados[0] else ["N"] + base_cols
    tabla_diseno = format_table(resultados, columns=cols) if cols else ""
    resumen = f"Cortante calculado: {len(resultados)} sección(es). Resultados: {out_path}"
    encabezado = FLUJO_CORTANTE_VIGA
    if viga_rows_para_tabla:
        viga_cols = ["nombre", "fc", "fy", "b", "h", "rec"] if viga_rows_para_tabla[0].get("nombre") else ["fc", "fy", "b", "h", "rec"]
        tabla_viga = format_table(viga_rows_para_tabla, columns=viga_cols)
        return f"{encabezado}Viga (propiedades)\n\n{tabla_viga}\n\nDiseño a cortante\n\n{tabla_diseno}\n\n{resumen}"
    return f"{encabezado}{resumen}\n\n{tabla_diseno}"


def handle_cortante_losa(args: list[str]) -> str:
    """cas cortante losa: usa losa + losa_cortante; muestra flujo, tabla losas y tabla diseño."""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    slab_rows = read_csv(project_path, "losa")
    cortantes = read_csv(project_path, "losa_cortante")
    if not slab_rows or not cortantes:
        raise InvalidInput("Defina losas y cortantes: cas losa define, cas losa cortante add <nombre_losa> <nombre> <Vu>")
    for s in slab_rows:
        for k in ("fc", "b", "h", "rec"):
            if k not in s or s[k] == "":
                raise InvalidInput(f"Losa incompleta en elements/losa.csv: falta {k}.")
    tiene_col_losa = "losa" in cortantes[0]
    una_sola_losa = len(slab_rows) == 1
    rows = []
    for slab in slab_rows:
        nom_slab = slab.get("nombre", "")
        for c in cortantes:
            if tiene_col_losa and c.get("losa", "") != nom_slab:
                continue
            if not una_sola_losa and not tiene_col_losa:
                continue
            rows.append(
                {
                    **slab,
                    "nombre": c.get("nombre", "—"),
                    "Vu": c.get("Vu", ""),
                    "losa": nom_slab,
                }
            )
    if not rows:
        raise InvalidInput("Ningún cortante coincide con una losa. Use: cas losa cortante add <nombre_losa> <nombre> <Vu>.")
    result = run("cortante", "losa", {"losas": rows})
    resultados = result.get("resultados", [])
    out_path = write_results_csv(project_path, "cortante_losa.csv", resultados)
    for i, r in enumerate(resultados):
        r["N"] = str(i + 1)
    base_cols = [k for k in resultados[0].keys() if k != "N"] if resultados else []
    cols = (["N", "losa"] + [k for k in base_cols if k != "losa"]) if resultados and "losa" in resultados[0] else ["N"] + base_cols
    tabla_diseno = format_table(resultados, columns=cols) if cols else ""
    resumen = f"Cortante calculado: {len(resultados)} sección(es). Resultados: {out_path}"
    slab_cols = ["nombre", "fc", "fy", "b", "h", "rec"] if slab_rows[0].get("nombre") else ["fc", "fy", "b", "h", "rec"]
    tabla_losa = format_table(slab_rows, columns=slab_cols)
    return f"{FLUJO_CORTANTE_LOSA}Losa (propiedades)\n\n{tabla_losa}\n\nDiseño a cortante\n\n{tabla_diseno}\n\n{resumen}"


def handle_results_cortante(args: list[str]) -> str:
    """cas results cortante"""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    rows = read_results_csv(project_path, "cortante_viga.csv")
    if not rows:
        raise InvalidInput("No hay resultados de cortante. Ejecute 'cas cortante viga' primero.")
    for i, row in enumerate(rows):
        row["N"] = str(i + 1)
    cols = ["N"] + [k for k in rows[0].keys() if k != "N"]
    return "Cortante\n\n" + format_table(rows, columns=cols, header_map=CORTANTE_HEADER_MAP)
