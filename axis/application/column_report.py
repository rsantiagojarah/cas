"""Exporta la memoria y su anexo desde un único resultado guardado; nunca ejecuta diseño."""
import json
from pathlib import Path

from axis.data.column_project import load_design
from axis.data.column_report_annex import write_column_annex
from axis.reportes.column_compact_report import TITLE, annex_datasets, build_compact_report, render_compact_markdown
from axis.reportes.column_design_text import render_design


def generate_column_report(project, name="general", *, complete=False, figure_builder, word_builder):
    project = Path(project)
    data = load_design(project)
    if data.get("through") != "resumen_pm":
        raise ValueError("Complete el diseño antes del reporte: cas columna diseno.")
    source_path = project / "results/columnas/diseno.json"
    source_bytes = source_path.read_bytes()
    if json.loads(source_bytes) != data:
        raise ValueError("El diseño cambió al comenzar el reporte; vuelva a ejecutarlo.")
    safe_name = "".join(c for c in name if c.isalnum() or c in ("-", "_")).strip() or "general"
    base = "columnas_reporte_" + safe_name
    output = project / "results"
    snapshot = data["inputs"]
    forces = [dict(row, P=row["Plot_P"], M2=row["Plot_M2"], M3=row["Plot_M3"],
                   Output_Case=row["Load_Case"], Ratio=row.get("Plot_Ratio"))
              for row in data["tables"].get("verificacion_pm", []) if row.get("Plot_P") is not None]
    names = {str(row["Unique_Name"]).upper() for row in snapshot.get("col_props", [])}
    images, image_parts = figure_builder(project, forces, snapshot.get("col_asignaciones", []),
                                         snapshot.get("diagramas", {}), names) if forces and names else ([], [])
    expected = {row.get("Diagrama_Ultimo") or row.get("Diagrama_Nominal")
                for row in snapshot.get("col_asignaciones", [])}
    missing = expected - {name for name, _ in images} - {None, ""}
    warnings = ["No se pudo incluir una figura para: " + ", ".join(sorted(missing)) + ". Revise el anexo numérico."] if missing else []
    datasets = annex_datasets(data)
    if warnings:
        datasets["presentacion"] = [dict(Estado="FIGURA NO GENERADA", Detalle=warning) for warning in warnings]
    annex = write_column_annex(output, base, data, datasets, source_bytes)
    md_path, docx_path = output / (base + ".md"), output / (base + ".docx")
    if complete:
        text = render_design(data)
        parts = [f"# {TITLE}\n", f"## Procedimiento y resultados\n\n```text\n{text}\n```\n", *image_parts]
        parts.append("## Anexos íntegros\n" + "\n".join(f"- [{label}]({target})" for label, target in annex["links"]))
        md_path.write_text("\n\n".join(parts), encoding="utf-8")
        word = word_builder(parts, str(docx_path), images or None)
        console = text
    else:
        report = build_compact_report(data)
        report.update(annex=annex, warnings=warnings)
        from axis.reportes.section_drawing import write_catalog_images

        write_catalog_images(report, output, base)
        markdown = render_compact_markdown(report, annex, images)
        md_path.write_text(markdown, encoding="utf-8")
        word = word_builder([f"# {TITLE}\n"], str(docx_path), images or None, report)
        console = "\n".join([*report["paragraphs"][:2], *[section["title"] + f" ({len(section['rows'])} filas seleccionadas)"
                                                        for section in report["stages"]]])
    if source_path.read_bytes() != source_bytes:
        raise ValueError("El diseño cambió durante la exportación; el reporte corresponde a la instantánea incluida en el anexo.")
    files = f"Reporte: {md_path}\n" + (f"Word: {docx_path}\n" if word else "Word no generado; revise la dependencia python-docx.\n")
    files += f"Anexo íntegro: {annex['zip']}\nFiguras: {len(images)}."
    return f"{TITLE}\n\n{console}\n\n{files}" + ("\n" + "\n".join(warnings) if warnings else "")
