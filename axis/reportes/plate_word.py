"""Estilos y tablas nativas del informe de placas, sin dependencias de cálculo."""

from docx import Document
from docx.shared import Inches, Cm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


def document(title):
    doc = Document()
    page = doc.sections[0]
    page.page_width, page.page_height = Cm(21), Cm(29.7)
    page.top_margin = page.bottom_margin = page.left_margin = page.right_margin = Inches(1)
    for name in ("Normal", "Title", "Heading 1", "Heading 2", "Heading 3", "Caption", "Footer"):
        style = doc.styles[name]
        style.font.name = "Arial Narrow"
        fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
        for attribute in list(fonts.attrib):
            if attribute.endswith("Theme"):
                del fonts.attrib[attribute]
        for slot in ("ascii", "hAnsi", "eastAsia", "cs"):
            fonts.set(qn("w:"+slot),"Arial Narrow")
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.font.size = Pt(14 if name == "Title" else (12 if name.startswith("Heading") else 11))
        style.paragraph_format.space_after = Pt(6)
        style.paragraph_format.line_spacing = 1.1
        if name.startswith("Heading"):
            style.paragraph_format.keep_with_next = True
    for border in doc.styles["Title"].element.xpath("./w:pPr/w:pBdr/w:bottom"):
        border.set(qn("w:val"), "nil")
    footer = page.footer.paragraphs[0]
    footer.alignment = 1
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)
    doc.add_paragraph(title, "Title")
    return doc


def number(value):
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "Sí" if value else "No"
    if isinstance(value, float):
        return f"{value:.5g}"
    return str(value)


def table(doc, headers, rows, widths=None):
    result = doc.add_table(rows=1, cols=len(headers))
    result.autofit = False
    widths = widths or [6.25 / len(headers)] * len(headers)
    widths = [width * min(1.0, 6.25 / sum(widths)) for width in widths]
    for column, width in zip(result.columns, widths):
        column.width = Inches(width)
    for cell, text, width in zip(result.rows[0].cells, headers, widths):
        cell.text = text
        cell.width = Inches(width)
        shade = OxmlElement("w:shd")
        shade.set(qn("w:fill"), "E7E6E6")
        cell._tc.get_or_add_tcPr().append(shade)
    repeat = OxmlElement("w:tblHeader")
    result.rows[0]._tr.get_or_add_trPr().append(repeat)
    for row in rows:
        cells = result.add_row().cells
        for cell, value, width in zip(cells, row, widths):
            cell.text = number(value)
            cell.width = Inches(width)
    borders = OxmlElement("w:tblBorders")
    for name in ("top", "left", "bottom", "right", "insideH", "insideV"):
        edge = OxmlElement("w:" + name)
        for key, value in (("val", "single"), ("sz", "4"), ("color", "D9D9D9")):
            edge.set(qn("w:" + key), value)
        borders.append(edge)
    result._tbl.tblPr.append(borders)
    for index, row in enumerate(result.rows):
        keep_row = OxmlElement("w:cantSplit")
        row._tr.get_or_add_trPr().append(keep_row)
        for cell in row.cells:
            padding = OxmlElement("w:tcMar")
            for side in ("left", "right"):
                edge = OxmlElement("w:" + side)
                edge.set(qn("w:w"), "40")
                edge.set(qn("w:type"), "dxa")
                padding.append(edge)
            cell._tc.get_or_add_tcPr().append(padding)
            cell.vertical_alignment = 0
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(3)
                paragraph.paragraph_format.line_spacing = 1.0
                paragraph.paragraph_format.keep_with_next = index == 0
                for run in paragraph.runs:
                    run.font.name = "Arial Narrow"
                    run.font.size = Pt(9)
                    run.bold = index == 0
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return result


def link(paragraph, label, url):
    relation = paragraph.part.relate_to(
        url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True
    )
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), relation)
    run = OxmlElement("w:r")
    text = OxmlElement("w:t")
    text.text = label
    run.append(text)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)
