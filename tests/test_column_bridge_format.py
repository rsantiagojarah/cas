"""Contrato del formato copiado: expresión, leyenda, sustitución y conclusión."""
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Mm

from axis.reportes.bridge_report_style import configure_document, finalize_document
from axis.reportes.column_calculation_blocks import add_calculation_block
from axis.reportes.column_formula_blocks import add_case_blocks


def test_format_uses_the_reference_typography_spacing_and_margins():
    doc = Document()
    configure_document(doc)
    section = doc.sections[0]
    assert round(section.page_width.mm, 1) == 210 and round(section.page_height.mm, 1) == 297
    assert all(getattr(section, margin) == Mm(25.4) for margin in
               ("left_margin", "right_margin", "top_margin", "bottom_margin"))
    for name in ("Normal", "Heading 1", "Heading 2", "Heading 3", "List Bullet"):
        assert doc.styles[name].font.name == "Arial Narrow" and doc.styles[name].font.size.pt == 11
        assert doc.styles[name].paragraph_format.line_spacing == 1.5
    assert round(doc.styles["Equation"].paragraph_format.left_indent.mm, 2) == 7


def test_block_follows_the_original_calc_sequence_and_does_not_repeat_numeric_legends():
    doc = Document()
    configure_document(doc)
    add_calculation_block(doc, "Radio de giro", "r=√(Ig/Ag)",
                          [dict(label="Eje X", operation="r X [cm]", expression="√(160000/1200)=11.547 cm"),
                           dict(label="Eje Y", operation="r Y [cm]", expression="√(90000/1200)=8.6603 cm")],
                          "r X = 11.547 cm; r Y = 8.6603 cm.")
    finalize_document(doc)
    paragraphs = doc.paragraphs
    formula = next(i for i, p in enumerate(paragraphs) if p._p.xpath("./m:oMath"))
    where = next(i for i, p in enumerate(paragraphs) if p.text == "Donde:")
    replacement = next(i for i, p in enumerate(paragraphs) if p.text == "Reemplazando los valores correspondientes:")
    conclusion = next(i for i, p in enumerate(paragraphs) if p.text.startswith("Por lo tanto,"))
    citation = next(i for i, p in enumerate(paragraphs) if p.text.startswith("Referencia normativa:"))
    assert formula < where < replacement < conclusion < citation
    assert sum(p.text == "Donde:" for p in paragraphs) == 1
    equations = [p for p in paragraphs if p._p.xpath("./m:oMath")]
    assert len(equations) == 3 and all(p.alignment == WD_ALIGN_PARAGRAPH.JUSTIFY for p in equations)
    from docx.oxml.ns import qn

    assert all(font.get(qn("w:ascii")) == "Arial Narrow" for p in equations for font in p._p.xpath(".//m:r/w:rPr/w:rFonts"))
    math_text = " ".join(value for p in equations for value in p._p.xpath(".//m:t/text()"))
    assert "cm cm" not in math_text
    assert not doc.tables and all(run.font.size.pt == 11 for p in paragraphs for run in p.runs)


def test_saved_axis_results_share_the_general_formula_and_remain_separate():
    doc = Document()
    configure_document(doc)
    item = dict(equations=[dict(Operacion="r X [cm]", Sustitucion="√(160000/1200)=11.547 cm"),
                           dict(Operacion="r Y [cm]", Sustitucion="√(90000/1200)=8.6603 cm")],
                orders={"X": {"r": 11.547}, "Y": {"r": 8.6603}}, delta={}, bd={}, property={})
    add_case_blocks(doc, item)
    text = "\n".join(p.text for p in doc.paragraphs)
    assert text.count("Donde:") == 1
    assert "r X [cm] = 11.547" in text and "r Y [cm] = 8.6603" in text
    assert item["orders"]["X"]["r"] == 11.547 and not doc.tables


def test_compact_tables_preserve_eleven_point_text_and_uniform_justification():
    from axis.reportes.native_tables import add_native_table

    doc = Document()
    configure_document(doc)
    doc.add_paragraph("Desarrollo del cálculo.")
    rows = [dict(Parametro="Valor numérico", Valor=123.45),
            dict(Parametro="Notación científica", Valor="4.18275 × 10⁹"), dict(Parametro="Omisión", Valor="No")]
    add_native_table(doc, dict(title="Resultados", rows=rows,
                              columns=[("Parametro", "Magnitud"), ("Valor", "Valor")], emphasize_rows=[0]))
    doc.tables[0].cell(1, 1).paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
    doc.tables[0].cell(2, 1).paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
    finalize_document(doc)
    cell = doc.tables[0].cell(1, 1)
    assert cell.paragraphs[0].paragraph_format.line_spacing == 1.0
    assert all(p.alignment == WD_ALIGN_PARAGRAPH.JUSTIFY
               for row in doc.tables[0].rows for cell in row.cells for p in cell.paragraphs)
    assert all(run.font.size.pt == 11 and run.bold for run in cell.paragraphs[0].runs)
    assert doc.paragraphs[0].paragraph_format.line_spacing == 1.5
    assert doc.tables[0].rows[0]._tr.xpath("./w:trPr/w:tblHeader")


def test_formula_and_complete_legend_are_kept_together():
    doc = Document()
    configure_document(doc)
    add_calculation_block(doc, "Rigidez", "EI=0.4EcIg/(1+βd)", [dict(expression="EI=1e9")], "EI = 1e9.")
    finalize_document(doc)
    start = next(i for i, p in enumerate(doc.paragraphs) if p.text == "Donde:")
    definitions = doc.paragraphs[start+1:start+5]
    assert all(p.paragraph_format.keep_with_next for p in definitions[:-1])
    assert definitions[-1].paragraph_format.keep_with_next is False
    assert all(p.paragraph_format.keep_together for p in definitions)
    assert all(p.paragraph_format.line_spacing == 1.15 for p in definitions)


def test_engineering_notation_formats_large_values_without_changing_input():
    from axis.reportes.column_report_review import engineering_text

    assert engineering_text(8135924720.1572) == "8.13592 × 10⁹"
    assert engineering_text(1e6) == "1 × 10⁶"
    assert engineering_text(None) == "NO REGISTRADO"
    assert engineering_text(1.0482) == "1.0482"
