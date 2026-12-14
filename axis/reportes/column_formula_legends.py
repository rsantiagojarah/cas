"""Ecuación editable seguida de su leyenda local con símbolos Word y unidades."""
import re

from docx.shared import Cm, Pt

from axis.reportes.column_formula_symbols import legend_definitions
from axis.reportes.word_equations import add_equation


def symbol_runs(paragraph, symbol):
    position = 0
    for match in re.finditer(r"_\{([^}]+)\}|_([A-Za-zα-ωΑ-Ω0-9]+)", symbol):
        if match.start() > position:
            paragraph.add_run(symbol[position:match.start()]).bold = True
        run = paragraph.add_run(match[1] or match[2])
        run.font.subscript = True
        run.bold = True
        position = match.end()
    if position < len(symbol):
        paragraph.add_run(symbol[position:]).bold = True


def add_formula_legend(container, expression, *, label="", definitions=None, reference_style=False):
    definitions = legend_definitions(expression, label) if definitions is None else definitions
    if not definitions:
        return
    heading = container.add_paragraph()
    heading.add_run("Donde:").bold = True
    paragraphs = [heading]
    for symbol, meaning in definitions:
        paragraph = container.add_paragraph(style="List Bullet")
        paragraph.paragraph_format.left_indent = Cm(1.1 if reference_style else .5)
        paragraph.paragraph_format.first_line_indent = Cm(-.5 if reference_style else -.25)
        paragraph.paragraph_format.tab_stops.add_tab_stop(Cm(1.1 if reference_style else .5))
        symbol_runs(paragraph, symbol)
        paragraph.add_run(" = " + meaning + ".")
        paragraphs.append(paragraph)
    for index, paragraph in enumerate(paragraphs):
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(1)
        paragraph.paragraph_format.line_spacing = 1.15 if reference_style else 1.0
        paragraph.paragraph_format.keep_with_next = index < len(paragraphs)-1
        paragraph.paragraph_format.keep_together = True
        for run in paragraph.runs:
            run.font.name = "Arial Narrow"
            run.font.size = Pt(11 if reference_style else 9)


def add_column_equation(container, paragraph, expression, *, label="", size=11):
    node = add_equation(paragraph, expression, size=size)
    paragraph.paragraph_format.keep_with_next = True
    add_formula_legend(container, expression, label=label)
    return node
