"""Secuencia de _calc copiada de reporting/deck_docx.py del proyecto de puente."""
from docx.shared import Mm, Pt

from axis.reportes.bridge_report_style import format_run, reference_equation
from axis.reportes.column_formula_legends import add_formula_legend
from axis.reportes.column_formula_symbols import legend_definitions


def add_calculation_block(document, title, formula, substitutions, result, *, reference="RNE E.060", metadata=""):
    from axis.reportes.calculation_layout import add_mathematical_steps, calculation_parts

    heading = document.add_heading(title, level=3)
    heading.paragraph_format.keep_with_next = True
    if metadata:
        paragraph = document.add_paragraph(metadata)
        paragraph.paragraph_format.keep_with_next = True
    intro = document.add_paragraph(style="Normal")
    intro.paragraph_format.keep_with_next = True
    format_run(intro.add_run("Para desarrollar esta verificación se emplea la siguiente expresión:"))
    definitions = []
    for expression in calculation_parts(formula):
        reference_equation(document.add_paragraph(), expression.strip())
        for item in legend_definitions(expression.strip(), title):
            if item not in definitions:
                definitions.append(item)
    add_formula_legend(document, formula, label=title, definitions=definitions, reference_style=True)
    replacing = document.add_paragraph(style="Normal")
    replacing.paragraph_format.space_before = Pt(3)
    replacing.paragraph_format.space_after = Pt(1)
    replacing.paragraph_format.keep_with_next = True
    format_run(replacing.add_run("Reemplazando los valores correspondientes:"))
    for item in substitutions:
        if item.get("label"):
            paragraph = document.add_paragraph(item["label"])
            paragraph.paragraph_format.left_indent = Mm(7)
            paragraph.paragraph_format.space_after = Pt(1)
            paragraph.paragraph_format.keep_with_next = True
        add_mathematical_steps(document, item["expression"], label=item.get("operation", ""), legends=False)
    conclusion = document.add_paragraph(style="Normal")
    conclusion.paragraph_format.space_before = Pt(2)
    conclusion.paragraph_format.space_after = Pt(3)
    format_run(conclusion.add_run("Por lo tanto, "))
    format_run(conclusion.add_run(result), bold=True)
    if reference:
        citation = document.add_paragraph(style="Normal")
        citation.paragraph_format.space_before = Pt(0)
        citation.paragraph_format.space_after = Pt(7)
        format_run(citation.add_run("Referencia normativa: "), bold=True)
        format_run(citation.add_run(reference), italic=True)
