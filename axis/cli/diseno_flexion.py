"""Diseno flexion: responsabilidad extraída del módulo handlers_diseno."""

from __future__ import annotations
from axis.core.exceptions import NoActiveProject, InvalidInput
from axis.core.project import get_active_project_path
from axis.core.database import read_csv, read_results_csv, write_results_csv
from axis.engine.engine import run
from axis.cli.tables import format_table
from axis.cli.handlers import get_base_path
from axis.cli.diseno_common import FLUJO_FLEXION_LOSA, FLUJO_FLEXION_VIGA


def handle_flexion_viga(args: list[str]) -> str:
    """cas flexion viga [viga|índice]: flujo viga+viga_momentos o vigas.csv; opcional filtrar por viga."""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    filtro_viga = args[0] if args else None
    viga_rows = read_csv(project_path, "viga")
    momentos = read_csv(project_path, "viga_momentos")
    viga_rows_para_tabla = []
    if viga_rows and momentos:
        for s in viga_rows:
            for k in ("fc", "fy", "b", "h", "rec"):
                if k not in s or s[k] == "":
                    raise InvalidInput(f"Viga incompleta en elements/viga.csv: falta {k}.")
        tiene_col_viga = "viga" in momentos[0]
        una_sola_viga = len(viga_rows) == 1
        rows = []
        for beam in viga_rows:
            nom_viga = beam.get("nombre", "")
            for m in momentos:
                if tiene_col_viga and m.get("viga", "") != nom_viga:
                    continue
                if not una_sola_viga and not tiene_col_viga:
                    continue
                rows.append(
                    {
                        **beam,
                        "nombre": m.get("nombre", "—"),
                        "Mu": m.get("Mu", ""),
                        "viga": nom_viga,
                    }
                )
        if rows:
            viga_rows_para_tabla = viga_rows
    if not viga_rows_para_tabla:
        rows = read_csv(project_path, "vigas")
        if not rows:
            raise InvalidInput(
                "Defina vigas con 'cas viga define' y 'cas viga momento add', o use "
                "'cas add viga <nombre> <fc> <fy> <b> <h> <rec> <Mu> [Vu]'."
            )
        required = ("fc", "fy", "b", "h", "rec", "Mu")
        for row in rows:
            missing = [k for k in required if k not in row or row[k] == ""]
            if missing:
                raise InvalidInput(f"Faltan columnas en vigas.csv: {missing}")
    result = run("flexion", "viga", {"vigas": rows})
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
                raise InvalidInput(f"No hay momentos para la viga '{nombre_filtro}'.")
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
    out_path = write_results_csv(project_path, "flexion_viga.csv", result.get("resultados", []))
    for i, r in enumerate(resultados):
        r["N"] = str(i + 1)
    base_cols = [k for k in resultados[0].keys() if k != "N"] if resultados else []
    cols = (["N", "viga"] + [k for k in base_cols if k != "viga"]) if resultados and "viga" in resultados[0] else ["N"] + base_cols
    tabla_diseno = format_table(resultados, columns=cols) if cols else ""
    resumen = f"Flexión calculada: {len(resultados)} momento(s). Resultados: {out_path}"
    encabezado = FLUJO_FLEXION_VIGA
    if viga_rows_para_tabla:
        viga_cols = ["nombre", "fc", "fy", "b", "h", "rec"] if viga_rows_para_tabla[0].get("nombre") else ["fc", "fy", "b", "h", "rec"]
        tabla_viga = format_table(viga_rows_para_tabla, columns=viga_cols)
        return f"{encabezado}Viga (propiedades)\n\n{tabla_viga}\n\nDiseño a flexión\n\n{tabla_diseno}\n\n{resumen}"
    return f"{encabezado}{resumen}\n\n{tabla_diseno}"


def handle_flexion_losa(args: list[str]) -> str:
    """cas flexion losa [nombre fc fy b h rec Mu] o usa losa + losa_momentos."""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    slab_rows_para_tabla = []
    if len(args) >= 8 and args[0].lower() == "add":
        rows = [{"nombre": args[1], "fc": args[2], "fy": args[3], "b": args[4], "h": args[5], "rec": args[6], "Mu": args[7]}]
    elif len(args) >= 7:
        rows = [{"nombre": args[0], "fc": args[1], "fy": args[2], "b": args[3], "h": args[4], "rec": args[5], "Mu": args[6]}]
    else:
        slab_rows = read_csv(project_path, "losa")
        momentos = read_csv(project_path, "losa_momentos")
        if slab_rows and momentos:
            for s in slab_rows:
                for k in ("fc", "fy", "b", "h", "rec"):
                    if k not in s or s[k] == "":
                        raise InvalidInput(f"Losa incompleta en elements/losa.csv: falta {k}.")
            tiene_col_losa = momentos and "losa" in momentos[0]
            una_sola_losa = len(slab_rows) == 1
            rows = []
            for slab in slab_rows:
                nom_slab = slab.get("nombre", "")
                for m in momentos:
                    if tiene_col_losa:
                        if m.get("losa", "") != nom_slab:
                            continue
                    elif not una_sola_losa:
                        continue
                    rows.append(
                        {
                            **slab,
                            "nombre": m.get("nombre", "—"),
                            "Mu": m.get("Mu", ""),
                            "losa": nom_slab,
                        }
                    )
            if not rows:
                raise InvalidInput("Ningún momento coincide con una losa. Use: cas losa momento add <nombre_losa> <nombre> <Mu>.")
            slab_rows_para_tabla = slab_rows
        else:
            rows = read_csv(project_path, "losas")
            if not rows:
                raise InvalidInput(
                    "Defina la losa con 'cas losa define' y 'cas losa momento add', o use: "
                    "cas flexion losa <nombre> <fc> <fy> <b> <h> <rec> <Mu>"
                )
            required = ("fc", "fy", "b", "h", "rec", "Mu")
            for row in rows:
                missing = [k for k in required if k not in row or row[k] == ""]
                if missing:
                    raise InvalidInput(f"Faltan columnas en losas.csv: {missing}")
    result = run("flexion", "losa", {"losas": rows})
    resultados = result.get("resultados", [])
    out_path = write_results_csv(project_path, "flexion_losa.csv", resultados)
    for i, r in enumerate(resultados):
        r["N"] = str(i + 1)
    base_cols = [k for k in resultados[0].keys() if k != "N"] if resultados else []
    cols = (["N", "losa"] + [k for k in base_cols if k != "losa"]) if resultados and "losa" in resultados[0] else ["N"] + base_cols
    tabla_diseno = format_table(resultados, columns=cols) if cols else ""
    resumen = f"Flexión calculada: {len(resultados)} momento(s). Resultados: {out_path}"
    encabezado = FLUJO_FLEXION_LOSA
    if slab_rows_para_tabla:
        slab_cols = ["nombre", "fc", "fy", "b", "h", "rec"] if slab_rows_para_tabla[0].get("nombre") else ["fc", "fy", "b", "h", "rec"]
        tabla_losa = format_table(slab_rows_para_tabla, columns=slab_cols)
        return f"{encabezado}Losa (propiedades)\n\n{tabla_losa}\n\nDiseño a flexión\n\n{tabla_diseno}\n\n{resumen}"
    return f"{encabezado}{resumen}\n\n{tabla_diseno}"


def handle_results_flexion(args: list[str]) -> str:
    """cas results flexion [viga|losa]"""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    tipo = (args[0].lower() if args else "viga").strip()
    if tipo == "losa":
        csv_name, titulo = "flexion_losa.csv", "Flexión (losas)"
    else:
        csv_name, titulo = "flexion_viga.csv", "Flexión (vigas)"
    rows = read_results_csv(project_path, csv_name)
    if not rows:
        raise InvalidInput(f"No hay resultados de flexión para {tipo}. Ejecute 'cas flexion {tipo}' primero.")
    for i, row in enumerate(rows):
        row["N"] = str(i + 1)
    cols = ["N"] + [k for k in rows[0].keys() if k != "N"]
    return f"{titulo}\n\n" + format_table(rows, columns=cols)
