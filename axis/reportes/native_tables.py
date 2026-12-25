"""Tablas y estilos Word reutilizables; conserva el orden del contenido recibido."""
from docx.enum.section import WD_ORIENT, WD_SECTION_START
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from axis.reportes.column_report_records import display


def setup_document(doc):
    from axis.reportes.bridge_report_style import configure_document

    configure_document(doc)


def orient(doc, landscape):
    desired = WD_ORIENT.LANDSCAPE if landscape else WD_ORIENT.PORTRAIT
    section = doc.sections[-1]
    if section.orientation != desired:
        section = doc.add_section(WD_SECTION_START.NEW_PAGE)
    section.orientation = desired
    section.page_width, section.page_height = (Cm(29.7), Cm(21)) if landscape else (Cm(21), Cm(29.7))


def add_link(paragraph, text, target):
    from docx.opc.constants import RELATIONSHIP_TYPE as RT

    relationship = paragraph.part.relate_to(target.replace("\\", "/"), RT.HYPERLINK, is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), relationship)
    run = OxmlElement("w:r")
    properties = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "1F4E79")
    properties.append(color)
    run.append(properties)
    element = OxmlElement("w:t")
    element.text = text
    run.append(element)
    link.append(run)
    paragraph._p.append(link)


def add_native_table(doc, section, *, container=None, width_cm=15.8):
    target = doc if container is None else container
    if section["rows"] and container is None:
        orient(doc, False)
    level = section.get("heading_level", 1)
    if section.get("show_title", True):
        if container is None:
            doc.add_heading(section["title"], level=level)
        else:
            target.add_paragraph(section["title"], style=f"Heading {level}")
    if section.get("note"):
        target.add_paragraph(section["note"]).paragraph_format.keep_with_next = True
    rows, columns = section["rows"], section["columns"]
    if not rows:
        target.add_paragraph(section.get("empty_text", "Sin resultados de evaluación."))
        return
    options = dict(rows=len(rows)+1, cols=len(columns))
    table = target.add_table(**options)
    table.autofit = False
    table.style = "Table Grid"
    usable = min(width_cm, 15.8)
    weights = [5 if field in ("Sustitucion", "Desarrollo", "Coordenadas") else
               4.5 if field in ("Archivo", "Motivo", "Expresion", "Columnas") or (field == "Valor" and len(columns) == 2) else
               2.5 if field in ("Seccion", "Nombre", "Parametro", "Combinacion") else 1.7 if field in
               ("Estado", "Classification", "Magnificacion", "Esbeltez", "Ignorar_2do_Orden") else .9 for field, _ in columns]
    weights = section.get("widths", weights)
    widths = [usable * weight / sum(weights) for weight in weights]
    for index, width in enumerate(widths):
        table.columns[index].width = Cm(width)
    header = table.rows[0]
    repeat = OxmlElement("w:tblHeader")
    header._tr.get_or_add_trPr().append(repeat)
    # Una lectura pública de cells por columna evita recorrer toda la cuadrícula por cada fila.
    for column, (field, label), width in zip(table.columns, columns, widths):
        cells = column.cells
        for index, cell in enumerate(cells):
            cell.width = Cm(width)
            value = rows[index-1].get(field) if index else label
            cell.text = display(value, field) if index else label
            cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            if index and field in section.get("math_fields", ()) and any(symbol in str(value) for symbol in "=≤≥<>"):
                excluded = {"Norma de diseño", "Convención axial", "Ejes de flexión"}
                if rows[index-1].get("Criterio") not in excluded:
                    from axis.reportes.calculation_layout import add_mathematical_steps

                    cell.text = ""
                    first = cell.paragraphs[0]._p
                    add_mathematical_steps(cell, str(value), label=rows[index-1].get("Criterio", ""), compact=True)
                    cell._tc.remove(first)
                else:
                    from axis.reportes.column_formula_legends import add_formula_legend

                    add_formula_legend(cell, str(value))
            emphasized = index > 0 and index-1 in section.get("emphasize_rows", ())
            if not index or emphasized:
                shade = OxmlElement("w:shd")
                shade.set(qn("w:fill"), "D9D9D9" if not index else "F0F0F0")
                cell._tc.get_or_add_tcPr().append(shade)
            for p in cell.paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                p.paragraph_format.space_after = Pt(1)
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.line_spacing = 1.0
                p.paragraph_format.keep_with_next = index == 0
                for run in p.runs:
                    run.font.name = "Arial Narrow"
                    run.font.size = Pt(11)
                    if not index or field not in section.get("math_fields", ()):
                        run.bold = index == 0 or emphasized
    for row in table.rows:
        no_split = OxmlElement("w:cantSplit")
        row._tr.get_or_add_trPr().append(no_split)
    from axis.reportes.bridge_report_style import format_table_geometry

    format_table_geometry(table, widths)
    if container is None:
        spacer = doc.add_paragraph()
        spacer.paragraph_format.space_before = spacer.paragraph_format.space_after = Pt(0)
        spacer.paragraph_format.line_spacing = Pt(2)
