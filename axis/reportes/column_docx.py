"""Memoria Word compacta: tablas nativas, desarrollo crítico e hipervínculos a anexos."""
from pathlib import Path
from docx import Document
from docx.shared import Cm
from axis.reportes.native_tables import add_link, add_native_table, orient, setup_document
from axis.reportes.column_report_parameters import LABELS, parameter_rows, location_caption



def create_column_docx(report, path, images=None):
    doc = Document()
    setup_document(doc)
    doc.add_heading(report["title"], level=0)
    for text in report["paragraphs"]:
        doc.add_paragraph(text)
    if report.get("autonomous"):
        from axis.reportes.column_standalone_docx import add_autonomous_body

        add_autonomous_body(doc, report, images)
        from axis.reportes.bridge_report_style import finalize_document

        finalize_document(doc)
        doc.save(str(path))
        return str(Path(path))
    if report.get("criteria"):
        add_native_table(doc, report["criteria"])
    add_native_table(doc, report["cases"])
    for section in [*report["introduction"], *report["stages"]]:
        add_native_table(doc, section)
    orient(doc, False)
    doc.add_heading("DESARROLLO DE CASOS CRÍTICOS", level=1)
    for item in report["details"]:
        doc.add_heading(item["title"], level=2)
        doc.add_paragraph(location_caption(item))
        fields = parameter_rows(item)
        add_native_table(doc, dict(title="Parámetros y resultados", rows=fields,
                                  columns=[("Parametro", "Parámetro"), ("Valor", "Valor")], note="", landscape=False, heading_level=3))
        if item["Paso"] == "bd":
            add_native_table(doc, dict(title="Contribuciones sostenidas del caso desarrollado", rows=item["Source"].get("Terms", []),
                                      columns=[("case", "Caso"), ("combination_factor", "Factor"),
                                               ("sustained_fraction", "Fracción sostenida"), ("P_case_tf", "P caso [tf]"),
                                               ("P_sost_tf", "P sostenida [tf]")], landscape=False, heading_level=3))
    doc.add_heading("ANEXOS DE CÁLCULO", level=1)
    for name, target in report.get("annex", {}).get("links", []):
        add_link(doc.add_paragraph(), name, target)
    if images:
        doc.add_heading("SUPERFICIES DE INTERACCIÓN", level=1)
    for index, (name, image) in enumerate(images or [], 1):
        doc.add_heading(f"Superficie de interacción – {name}", level=2)
        doc.add_picture(str(image), width=Cm(17.5))
        doc.add_paragraph(f"Figura {index}. Superficie P–M2–M3 de la sección {name}.", style="Caption")
    doc.save(str(path))
    return str(Path(path))
