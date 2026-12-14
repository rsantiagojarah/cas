"""Método de fibras en ecuaciones Word nativas, sin fórmulas dentro de prosa."""
from axis.reportes.bridge_report_style import reference_equation
from axis.reportes.column_fiber_method import method_sections
from axis.reportes.column_formula_legends import add_formula_legend


def add_fiber_method(document, catalog):
    for item in method_sections(catalog):
        paragraph = document.add_paragraph(item["text"])
        if not item["equations"]:
            continue
        paragraph.paragraph_format.keep_with_next = True
        for expression in item["equations"]:
            reference_equation(document.add_paragraph(), expression)
        add_formula_legend(document, "", definitions=item["symbols"], reference_style=True)
