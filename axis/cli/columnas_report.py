"""Columnas report: responsabilidad extraída del módulo columnas_report."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.core.database import read_csv, read_results_csv, read_json
from axis.cli.columnas_common import _project
from axis.cli.columnas_report_assets import _generar_docx_columnas, _imagenes_diagramas_columnas
from axis.data.column_project import load_design
from axis.reportes.column_design_text import render_design


def handle_columna_report(args: list[str]) -> str:
    """cas columna report [nombre]

    Genera reporte consolidado del diseño E.060 (Markdown y Word), consumiendo
    el resultado guardado y agregando gráficos 3D de superficies de interacción
    con los esfuerzos finales de cada columna, agrupados por diagrama asignado
    (igual estilo que el reporte de muros).
    """
    pp = _project()

    try:
        data = load_design(pp)
        if data.get("through") != "resumen_pm":
            raise InvalidInput("Complete el diseño antes del reporte: cas columna diseno.")
        texto_diseno = render_design(data)
    except InvalidInput:
        raise
    except Exception as e:
        raise InvalidInput(f"No se pudo leer el diseño guardado: {e}") from e

    titulo_rep = "REPORTE DE DISEÑO DE COLUMNAS E.060"
    md_partes: list[str] = [f"# {titulo_rep}\n"]
    md_partes.append(f"## Procedimiento y resultados\n\n```text\n{texto_diseno}\n```\n")

    snapshot = data["inputs"]
    esfuerzos_fin = [dict(r, P=r["Plot_P"], M2=r["Plot_M2"], M3=r["Plot_M3"], Output_Case=r["Load_Case"], Ratio=r["Plot_Ratio"])
                     for r in data["tables"]["verificacion_pm"] if r.get("Plot_P") is not None]
    asignaciones = snapshot["col_asignaciones"]
    diagramas = snapshot["diagramas"]
    props = snapshot["col_props"]
    props_unique = {str(r.get("Unique_Name", "")).strip().upper() for r in props}

    imagenes: list[tuple[str, str]] = []
    if esfuerzos_fin and asignaciones and diagramas and props_unique:
        imagenes, bloques_md = _imagenes_diagramas_columnas(pp, esfuerzos_fin, asignaciones, diagramas, props_unique)
        if bloques_md:
            md_partes.append("## Superficies de interacción P-M\n")
            md_partes.extend(bloques_md)

    nombre = args[0].strip() if args else "general"
    nombre_limpio = "".join(c for c in nombre if c.isalnum() or c in ("-", "_")).strip() or "general"
    base = f"columnas_reporte_{nombre_limpio}"
    results_dir = pp / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    md_path = results_dir / f"{base}.md"
    docx_path = results_dir / f"{base}.docx"

    salidas = [f"{titulo_rep}\n{'=' * 50}\n\n", texto_diseno]

    try:
        md_path.write_text("\n\n".join(md_partes), encoding="utf-8")
        docx_ok = _generar_docx_columnas(md_partes, str(docx_path), imagenes or None)
        msg = f"Reporte guardado en results/: '{base}.md'"
        if docx_ok:
            msg += f", '{base}.docx'"
        if imagenes:
            msg += f" ({len(imagenes)} diagrama(s) P-M)"
        salidas.append(f"\n\n{'-' * 50}\n\n{msg}")
    except Exception as e:
        salidas.append(f"\n\n{'-' * 50}\n\nNo se pudo guardar reporte: {e}")

    return "\n".join(salidas)
