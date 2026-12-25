"""Composición Word de la memoria autónoma, vertical y sin notas operativas."""
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm
from docx.oxml import OxmlElement

from axis.reportes.native_tables import add_link, add_native_table
from axis.reportes.column_report_sections import table
from axis.reportes.column_report_review import (
    full_development, ordered_cases, percent_text, precision_table,
)
from axis.reportes.column_formula_blocks import add_case_blocks, add_governing_blocks, add_q_blocks, add_radial_block
from axis.reportes.column_calculation_blocks import add_calculation_block
from axis.reportes.column_report_audit import number_text
from axis.reportes.column_template_tables import template_axes, template_case_parameters, template_criteria, template_matrices


def section_table(doc, title, rows, columns, level=2):
    item = table(title, rows, columns)
    item.update(heading_level=level, empty_text="NO REGISTRADO")
    add_native_table(doc, item)


def add_catalog(doc, catalog):
    for index, item in enumerate(catalog, 1):
        if index == 1:
            doc.add_heading("2 Secciones y armados", level=1)
        doc.add_heading(f"2.{index} {item['type']} — {item['name']} — {item['count']} elementos", level=2)
        parameters = [row for row in item["parameters"] if row["Parametro"] not in ("Sección", "Tipo", "Número de elementos")]
        image = item.get("image")
        if image:
            panel = doc.add_table(rows=1, cols=2)
            panel.autofit = False
            panel.columns[0].width, panel.columns[1].width = Cm(6.8), Cm(9)
            left, right = panel.rows[0].cells
            panel.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
            left.width, right.width = Cm(6.8), Cm(9)
            p = left.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.add_run().add_picture(image, width=Cm(6.6))
            data = table("Geometría y materiales", parameters, (("Parametro", "Parámetro"), ("Valor", "Valor")))
            data.update(heading_level=3, widths=[1.15, 1])
            add_native_table(doc, data, container=right, width_cm=8.7)
        else:
            section_table(doc, "Geometría y materiales", parameters, (("Parametro", "Parámetro"), ("Valor", "Valor")), 3)
        section_table(doc, "Coordenadas de barras longitudinales", item["bars"],
                      (("Barra", "Barra"), ("x", "x [cm]"), ("y", "y [cm]"), ("Diametro", "Ø [mm]"), ("Area", "As [cm²]")), 3)
        section_table(doc, "Contornos de concreto", item["contours"], (("Contorno", "Contorno"), ("Coordenadas", "Vértices (x,y) [cm]")), 3)
        precision = [dict(row, Tolerancia=percent_text(row["Tolerancia"]), Error=percent_text(row["Error"])) for row in item["accuracy"]]
        section_table(doc, "Precisión de las superficies", precision,
                      (("Superficie", "Superficie"), ("Tolerancia", "Tolerancia [%]"), ("Error", "Error estimado [%]"),
                       ("Angulos", "Ángulos"), ("Estaciones", "Estaciones"), ("Estado", "Resultado")), 3)


def add_worked_case(doc, item, *, full=True, index=1):
    from axis.reportes.column_report_case import case_content

    doc.add_heading(f"4.{index} Caso gobernante — {item['section']}", level=2)
    for part in case_content(item):
        if part["kind"] == "paragraph":
            if not full and part["text"].startswith(("M2c=", "Mmín se aplica")):
                continue
            if part["text"].startswith("M2c="):
                assignment = item["assignment"]
                values = (f"θ={number_text(assignment.get('Giro'))}°; d2={number_text(assignment.get('Origen2'))} m; "
                          f"d3={number_text(assignment.get('Origen3'))} m")
                add_calculation_block(doc, "Transformación de esfuerzos ETABS–CAD", part["text"], [dict(expression=values)],
                                      "se aplican el giro y la traslación definidos para la sección CAD.", reference="")
            elif part["text"].startswith("η="):
                add_radial_block(doc, item, part["text"])
            else:
                paragraph = doc.add_paragraph(part["text"])
                if part["text"].startswith(("Piso:", "Referencia ETABS")):
                    paragraph.paragraph_format.keep_with_next = True
        elif any(field == "Sustitucion" for field, _ in part["columns"]):
            if full:
                add_case_blocks(doc, item)
            else:
                add_native_table(doc, template_case_parameters(item))
        elif part["title"] == "Precisión de la consulta gobernante":
            add_native_table(doc, dict(precision_table(item), heading_level=3))
        else:
            add_native_table(doc, part)


def add_autonomous_body(doc, report, images):
    body = report["autonomous"]
    cases = ordered_cases(body["cases"])
    if cases:
        source = cases[0]["source"]
        paragraph = doc.add_paragraph()
        paragraph.add_run("Hipótesis gobernante: ").bold = True
        paragraph.add_run(f"{source['Story']}, columna {source['Unique_Name']}; "
                          f"{source.get('Load_Case', 'NO REGISTRADO')}; estación {number_text(source.get('Station'))} m; "
                          f"η = {number_text(source.get('Ratio'))}; {source.get('Estado', 'SIN VERIFICAR')}.")
    doc.add_heading("1 Datos generales y criterios", level=1)
    for title, section in (("1.1 Datos generales y alcance", body["metadata"]),
                           ("1.2 Criterios de diseño", template_criteria(report)), ("1.3 Combinaciones de carga", report["cases"])):
        add_native_table(doc, dict(section, title=title, heading_level=2))
    doc.add_heading("Método de obtención de resistencias", level=2)
    from axis.reportes.column_method_docx import add_fiber_method

    add_fiber_method(doc, body["catalog"])
    add_catalog(doc, body["catalog"])
    doc.add_heading("3 Estabilidad y magnificación", level=1)
    add_native_table(doc, dict(body["stability"], title="3.1 Estabilidad global por piso", heading_level=2))
    add_q_blocks(doc, body["q_equations"])
    add_native_table(doc, dict(body["controls"], title="3.2 Valores gobernantes por control", heading_level=2))
    add_governing_blocks(doc, body["control_equations"]["rows"])
    doc.add_heading("4 Verificación de flexocompresión", level=1)
    for index, item in enumerate(cases, 1):
        add_worked_case(doc, item, full=full_development(item, cases[0]), index=index)
    doc.add_heading("5 Resultados por columna y piso", level=1)
    add_native_table(doc, dict(template_axes(body), heading_level=2))
    for section in template_matrices(body):
        add_native_table(doc, dict(section, heading_level=2))
    if report["issues"]["rows"]:
        section_table(doc, "CONTROLES SIN CONFORMIDAD", report["issues"]["rows"],
                      (("Story", "Piso"), ("Unique_Name", "Col."), ("Paso", "Control"),
                       ("Estado", "Resultado"), ("Motivo", "Condición de evaluación")))
    add_native_table(doc, dict(body["summary"], title="5.4 Resultado general", heading_level=2))
    from axis.reportes.column_shear_docx import add_shear_docx

    add_shear_docx(doc, body.get("shear"))
    surface_chapter = 7 if body.get("shear") else 6
    for index, (name, image) in enumerate(images or [], 1):
        doc.add_page_break()
        if index == 1:
            doc.add_heading(f"{surface_chapter} Superficies de interacción", level=1)
        doc.add_heading(f"{surface_chapter}.{index} {name}", level=2)
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.add_run().add_picture(str(image), width=Cm(15.8))
        doc.add_paragraph(f"Figura {index}. Superficie P–M2–M3 de diseño y demandas de la sección {name}.", style="Caption")
        selected = [item["source"] for item in cases if item["section"] == name]
        section_table(doc, "Comprobación gobernante de la sección", selected,
                      (("Story", "Piso"), ("Unique_Name", "Columna"), ("Pu", "Pu [tf]"),
                       ("M2", "M2 [tf·m]"), ("M3", "M3 [tf·m]"), ("Ratio", "η radial"), ("Estado", "Resultado")), 3)
    if report.get("annex"):
        doc.add_heading("Anexos de cálculo", level=1)
        for name, target in report["annex"]["links"]:
            add_link(doc.add_paragraph(), name, target)
