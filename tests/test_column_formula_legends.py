"""Leyendas locales de las expresiones, con unidades y significados inequívocos."""
from docx import Document
from docx.oxml.ns import qn
import pytest

from axis.reportes.calculation_layout import add_mathematical_steps
from axis.reportes.column_formula_legends import add_column_equation
from axis.reportes.column_formula_symbols import legend_definitions


def meaning(expression):
    return dict(legend_definitions(expression))


def test_end_moment_m2_is_distinct_from_local_axis_m2():
    end = meaning("Cm=max[0.4,0.6+0.4(M1/M2)]")
    local = meaning("M2c=M2−P·d3")
    assert "extremos" in end["M_2"] and "eje local 2" in local["M_2"]
    assert "tf·m" in end["M_2"] and "tf·m" in local["M_2"]


def test_pu_uses_kgf_in_magnification_and_tf_in_minimum_moment():
    delta = meaning("δ=max[1,Cm/(1−Pu/(0.75Pc))]")
    minimum = meaning("Mmín=Pu×(0.015+0.03h)")
    assert "[kgf]" in delta["P_u"] and "[kgf]" in delta["P_c"]
    assert "[tf]" in minimum["P_u"] and "positiva" in minimum["P_u"]
    assert "[m]" in minimum["h"] and "[tf·m]" in minimum["M_{min}"]
    assert "[tf]" in meaning("(Pu/η,M2/η,M3/η)=(-20,2,3)")["P_u"]


def test_fiber_reduction_keeps_internal_kgf_separate_from_output_tf():
    reduction = meaning("L=min(0.1f’cAg,0.70Pb); φ=max[0.70,0.90/(1+0.20Pn/L)]")
    assert all("[kgf]" in reduction[field] for field in ("L", "P_n", "P_b"))
    assert "[tf]" in meaning("P0=[0.85f’c(Ag−As)+fyAs]/1000")["P_0"]


@pytest.mark.parametrize("expression,label", [
    ("r=√(32552/625)=7.21 cm", "r X [cm]"),
    ("λ=1×350/7.21=48.5", "λ X"),
    ("min[34−12×1,40]=22", "Límite para omitir segundo orden X"),
    ("15/21=.71", "βd"),
    ("Pc=π²EI/(k·lu)²", "Pc X [kgf]"),
    ("Q=500×.004/60=.033", "Q X"),
    ("η=.8; t=1/η=1.25", ""),
    ("M2CAD=cosθ·M2c+sinθ·M3c", ""),
])
def test_each_rendered_formula_has_its_own_immediate_legend(expression, label):
    doc = Document()
    add_mathematical_steps(doc, expression, label=label)
    equations = doc.element.xpath(".//w:p[m:oMathPara]")
    assert equations
    for paragraph in equations:
        after = paragraph.getnext()
        assert "".join(after.xpath(".//w:t/text()")) == "Donde:"
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "[" in text and "Donde:" in text
    assert "_{" not in text


def test_legend_is_native_editable_text_with_subscripts_and_readable_units():
    doc = Document()
    add_column_equation(doc, doc.add_paragraph(), "EI=0.4EcIg/(1+βd)")
    assert len(doc.element.xpath(".//m:oMath")) == 1
    assert doc.element.xpath('.//w:vertAlign[@w:val="subscript"]')
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "rigidez efectiva a flexión [kgf·cm²]" in text
    assert "módulo de elasticidad del concreto [kgf/cm²]" in text
    assert "inercia bruta" in text
    assert all(p.paragraph_format.keep_with_next for p in doc.paragraphs[:-1])


def test_surface_sign_conversion_has_its_own_force_units():
    sign = meaning("P_ETABS<0: compresión; N=−P_ETABS en superficies de interacción")
    assert "negativa" in sign["P_{ETABS}"] and "positiva" in sign["N"]
    assert "[tf]" in sign["N"]


def test_criterion_cell_keeps_its_equation_legend_and_units():
    from axis.reportes.native_tables import add_native_table

    doc = Document()
    section = dict(title="Criterios", rows=[dict(Criterio="Rigidez efectiva", Expresion="EI=0.4EcIg/(1+βd)")],
                   columns=[("Criterio", "Criterio"), ("Expresion", "Expresión")], math_fields={"Expresion"})
    add_native_table(doc, section)
    cell = doc.tables[0].rows[1].cells[1]
    equation = cell._tc.xpath(".//w:p[m:oMathPara]")[0]
    assert "".join(equation.getnext().xpath(".//w:t/text()")) == "Donde:"
    assert "kgf·cm²" in cell.text and "kgf/cm²" in cell.text
