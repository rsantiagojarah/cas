"""Tablas y estilos Word reutilizables; conserva el orden del contenido recibido."""
from docx.enum.section import WD_ORIENT, WD_SECTION_START
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from axis.reportes.column_report_records import display, finite


def setup_document(doc):
    for name in ("Normal", "Title", "Heading 1", "Heading 2", "Heading 3", "Caption"):
        style = doc.styles[name]
        style.font.name = "Arial Narrow"
        style.font.color.rgb = None
        style.font.size = Pt(9 if name == "Caption" else 10 if name == "Normal" else 16 if name == "Title" else 12)
        style.paragraph_format.space_after = Pt(4)
        style.paragraph_format.line_spacing = 1.0
    doc.styles["Normal"].paragraph_format.keep_with_next = False
    for border in doc.styles["Title"].element.xpath("./w:pPr/w:pBdr"):
        border.getparent().remove(border)
    orient(doc, False)
    footer = doc.sections[0].footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    footer.add_run("CAS — Columnas E.060     Página ")
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)
    for run in footer.runs:
        run.font.size = Pt(8)


def orient(doc, landscape):
    desired = WD_ORIENT.LANDSCAPE if landscape else WD_ORIENT.PORTRAIT
    section = doc.sections[-1]
    if section.orientation != desired:
        section = doc.add_section(WD_SECTION_START.NEW_PAGE)
    section.orientation = desired
    section.page_width, section.page_height = (Cm(29.7), Cm(21)) if landscape else (Cm(21), Cm(29.7))
    section.top_margin = section.bottom_margin = Cm(1.65)
    section.left_margin = section.right_margin = Cm(1.6)
    section.header_distance = section.footer_distance = Cm(.7)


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


def add_native_table(doc, section):
    if section["rows"]:
        orient(doc, False)
    doc.add_heading(section["title"], level=section.get("heading_level", 1))
    if section.get("note"):
        doc.add_paragraph(section["note"]).paragraph_format.keep_with_next = True
    rows, columns = section["rows"], section["columns"]
    if not rows:
        doc.add_paragraph(section.get("empty_text", "Sin resultados de evaluación."))
        return
    table = doc.add_table(rows=len(rows)+1, cols=len(columns))
    table.autofit = False
    table.style = "Table Grid"
    usable = 17.8
    weights = [4.5 if field in ("Archivo", "Motivo") else 2.5 if field in ("Seccion", "Nombre") else 1.7 if field in
               ("Estado", "Classification", "Magnificacion", "Esbeltez", "Ignorar_2do_Orden") else .9 for field, _ in columns]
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
            if index and field not in ("Story", "Unique_Name", "Tipo", "Caso", "Codigo", "Ref") and finite(value, None) is not None:
                cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
            if not index:
                shade = OxmlElement("w:shd")
                shade.set(qn("w:fill"), "D9E2F3")
                cell._tc.get_or_add_tcPr().append(shade)
            for p in cell.paragraphs:
                p.paragraph_format.space_after = Pt(1)
                p.paragraph_format.space_before = Pt(1)
                p.paragraph_format.keep_with_next = index == 0
                for run in p.runs:
                    run.font.name = "Arial Narrow"
                    run.font.size = Pt(9.5)
                    run.bold = index == 0
    for row in table.rows:
        no_split = OxmlElement("w:cantSplit")
        row._tr.get_or_add_trPr().append(no_split)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
