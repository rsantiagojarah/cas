"""Formato copiado de deck_docx.py del proyecto DISEÑO_PUENTE_VIGA_1TRAMO.

Origen: _configure_document, _font_style, _header_footer y _format_run.
Solo se sustituyen los textos propios del puente por los de columnas.
"""
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt, RGBColor
from docx.text.paragraph import Paragraph

from axis.reportes.word_equations import add_equation


FONT = "Arial Narrow"
FONT_SIZE = 11
CONTENT_CM = 15.8


def format_run(run, *, bold=False, italic=False):
    run.font.name = FONT
    run.font.size = Pt(FONT_SIZE)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = RGBColor.from_string("000000")
    fonts = run._element.get_or_add_rPr().rFonts
    for name in ("ascii", "hAnsi", "eastAsia"):
        fonts.set(qn("w:" + name), FONT)


def configure_document(document):
    section = document.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.top_margin = section.bottom_margin = Mm(25.4)
    section.left_margin = section.right_margin = Mm(25.4)
    section.header_distance = section.footer_distance = Mm(12.7)
    for name, before, after in (("Normal", 0, 4), ("Title", 0, 10), ("Subtitle", 0, 8),
                                ("Heading 1", 14, 7), ("Heading 2", 10, 4), ("Heading 3", 7, 3),
                                ("Caption", 0, 4), ("List Bullet", 0, 2)):
        style = document.styles[name]
        style.font.name = FONT
        style.font.size = Pt(FONT_SIZE)
        style.font.color.rgb = RGBColor.from_string("000000")
        style.font.bold = name.startswith("Heading") or name == "Title"
        style.font.italic = name == "Caption"
        for font in ("ascii", "hAnsi", "eastAsia"):
            style.element.get_or_add_rPr().rFonts.set(qn("w:" + font), FONT)
        pf = style.paragraph_format
        pf.space_before, pf.space_after = Pt(before), Pt(after)
        pf.line_spacing = 1.5
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf.keep_with_next = name.startswith("Heading")
    document.styles["Title"].font.size = Pt(22)
    document.styles["Title"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    document.styles["Title"].paragraph_format.line_spacing = 1.0
    for border in document.styles["Title"].element.xpath("./w:pPr/w:pBdr"):
        border.getparent().remove(border)
    bullet = document.styles["List Bullet"].paragraph_format
    bullet.left_indent, bullet.first_line_indent = Mm(11), Mm(-5)
    if "Equation" not in document.styles:
        document.styles.add_style("Equation", WD_STYLE_TYPE.PARAGRAPH)
    equation = document.styles["Equation"]
    equation.font.name, equation.font.size = FONT, Pt(FONT_SIZE)
    equation.paragraph_format.left_indent = Mm(7)
    equation.paragraph_format.right_indent = Mm(5)
    equation.paragraph_format.space_before = Pt(2)
    equation.paragraph_format.space_after = Pt(4)
    equation.paragraph_format.line_spacing = 1.5
    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    format_run(header.add_run("MEMORIA DE CÁLCULO — COLUMNAS RNE E.060"), bold=True)
    borders, border = OxmlElement("w:pBdr"), OxmlElement("w:bottom")
    for name, value in (("val", "single"), ("sz", "5"), ("space", "4"), ("color", "B7C6CC")):
        border.set(qn("w:" + name), value)
    borders.append(border)
    header._p.get_or_add_pPr().append(borders)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    format_run(footer.add_run("DISEÑO ESTRUCTURAL — Página "))
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)
    format_run(footer.add_run(" de "))
    total = OxmlElement("w:fldSimple")
    total.set(qn("w:instr"), "NUMPAGES")
    footer._p.append(total)


def reference_equation(paragraph, expression):
    """La expresión se imprime como en _add_native_equation: un párrafo justificado."""
    paragraph.style = "Equation"
    node = add_equation(paragraph, expression, size=FONT_SIZE, display=False)
    for properties in node.iter(qn("w:rPr")):
        fonts = properties.find(qn("w:rFonts"))
        for name in ("ascii", "hAnsi", "eastAsia"):
            fonts.set(qn("w:" + name), FONT)
        color = OxmlElement("w:color")
        color.set(qn("w:val"), "000000")
        properties.append(color)
    pf = paragraph.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.line_spacing = 1.5
    pf.space_before, pf.space_after = Pt(2), Pt(4)
    pf.keep_with_next = True
    return node


def finalize_document(document):
    """_enforce_uniform_typography del ejemplo, incluyendo las tablas anidadas."""
    paragraphs = [Paragraph(element, document) for element in document.element.body.xpath(".//w:p")]
    for section in document.sections:
        paragraphs.extend(section.header.paragraphs)
        paragraphs.extend(section.footer.paragraphs)
    for paragraph in paragraphs:
        title = paragraph.style.name == "Title"
        in_table = next(paragraph._p.iterancestors(qn("w:tc")), None) is not None
        legend = paragraph.style.name == "List Bullet"
        spacer = not paragraph.text.strip() and not paragraph._p.xpath(".//w:drawing | .//m:oMath")
        pf = paragraph.paragraph_format
        pf.line_spacing = Pt(2) if spacer and not in_table else 1.0 if title or in_table else 1.15 if legend else 1.5
        if in_table:
            pf.space_before, pf.space_after = Pt(0), Pt(1)
            pf.keep_together = True
            if paragraph.text.strip():
                paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        elif paragraph.text.strip():
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER if title else WD_ALIGN_PARAGRAPH.JUSTIFY
        for run in paragraph.runs:
            bold, italic = run.bold, run.italic
            format_run(run)
            run.bold, run.italic = bold, italic
            if title:
                run.font.size = Pt(22)


def format_table_geometry(table, widths):
    """Geometría y márgenes copiados de _table y _set_table_geometry."""
    twips = [Cm(width).twips for width in widths]
    properties = table._tbl.tblPr
    width = properties.find(qn("w:tblW"))
    width.set(qn("w:type"), "dxa")
    width.set(qn("w:w"), str(sum(twips)))
    indent = OxmlElement("w:tblInd")
    indent.set(qn("w:type"), "dxa")
    indent.set(qn("w:w"), "0")
    properties.append(indent)
    for index, row in enumerate(table.rows):
        for cell in row.cells:
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            margins = OxmlElement("w:tcMar")
            for tag, value in (("top", 45 if not index else 30), ("bottom", 45 if not index else 30),
                               ("start", 80 if not index else 75), ("end", 80 if not index else 75)):
                node = OxmlElement("w:" + tag)
                node.set(qn("w:w"), str(value))
                node.set(qn("w:type"), "dxa")
                margins.append(node)
            cell._tc.get_or_add_tcPr().append(margins)
