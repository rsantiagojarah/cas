"""Notación Word editable y conservación de la estructura matemática, sin COM."""
from copy import deepcopy

from docx import Document
from docx.oxml.ns import qn

from axis.reportes.calculation_layout import add_control_developments, add_case_substitutions, calculation_parts
from axis.reportes.math_syntax import mathematical_text
from axis.reportes.word_equations import add_equation


def text(node):
    return "".join(t.text or "" for t in node.iter(qn("m:t")))


def test_radius_and_buckling_equations_have_native_fractions_roots_and_powers():
    doc = Document()
    add_equation(doc.add_paragraph(), "r_X=√(32552.08/625)=7.216878 cm")
    add_equation(doc.add_paragraph(), "Pc=π²×1.499905e+09/(1×350)² kgf")
    assert len(doc.element.xpath(".//m:rad")) == 1
    assert len(doc.element.xpath(".//m:f")) == 2
    assert len(doc.element.xpath(".//m:sSup")) == 3
    assert len(doc.element.xpath(".//m:sSub")) >= 2
    assert not any("kgf" in text(n) or "cm" in text(n) for n in doc.element.xpath(".//m:sup"))
    assert "7.2169" in text(doc.element) and "e+09" not in text(doc.element)


def test_nested_magnification_fraction_is_not_plain_text_inside_maximum():
    doc = Document()
    add_equation(doc.add_paragraph(), "δ_X=max[1,Cm/(1−41984.91/(0.75Pc))]=1.19823")
    assert len(doc.element.xpath(".//m:f")) == 2
    assert "/" not in text(doc.element) and "^" not in text(doc.element)
    assert "1.1982" in text(doc.element) and "−" in text(doc.element)


def test_division_associates_left_and_keeps_following_product_outside_fraction():
    doc = Document()
    node = add_equation(doc.add_paragraph(), "a/b·c/d")
    fractions = list(node.iter(qn("m:f")))
    assert len(fractions) == 2
    assert text(fractions[0].find(qn("m:num"))) == "ab · c"
    assert text(fractions[0].find(qn("m:den"))) == "d"
    assert text(fractions[1].find(qn("m:num"))) == "a"
    assert text(fractions[1].find(qn("m:den"))) == "b"


def test_scientific_values_and_small_negative_values_keep_scale_and_sign():
    assert mathematical_text("EI=1e+09 kgf·cm²") == "EI=1·10^{9} kgf·cm^2"
    assert mathematical_text("M2=-0.0000123456") == "M_2=−1.2346·10^{−5}"
    assert mathematical_text("δ=1.00004") == "δ=1.00004"
    assert "0.0049665" in mathematical_text("Q=514.2779×0.0049665/56.00552")


def test_formal_development_is_not_a_table_of_source_strings():
    doc = Document()
    section = dict(rows=[dict(Control="λ X", Story="S1", Unique_Name="C1", Combinacion="C02; s=0 m",
                              Desarrollo="r=√(32552.08/625)=7.216878 cm; λ=1×350/7.216878=48.49742; límite en compresión=100")])
    before = deepcopy(section)
    add_control_developments(doc, section)
    assert section == before and not doc.tables
    assert doc.element.xpath(".//m:rad") and doc.element.xpath(".//m:f")
    assert "S1" in "\n".join(p.text for p in doc.paragraphs)
    assert all(font.get(qn("w:ascii")) == "Cambria Math" for font in doc.element.xpath(".//m:r/w:rPr/w:rFonts"))


def test_case_equations_identify_critical_load_and_do_not_repeat_cm_assignment():
    doc = Document()
    add_case_substitutions(doc, dict(rows=[
        dict(Operacion="Pc X [kgf]", Sustitucion="π²×1.499905e+09/(1×350)² = 120844.2"),
        dict(Operacion="Cm X", Sustitucion="Envolvente Max/Min: Cm=1 = 1"),
    ]))
    equations = doc.element.xpath(".//m:oMath")
    assert text(equations[0]).startswith("Pc , X = ")
    assert text(equations[1]).count("=") == 1
    assert len(calculation_parts("M3c=M3+P·d2. M2CAD=cosθ·M2c+sinθ·M3c")) == 2


def test_end_moment_ratio_has_native_subscripts_and_explicit_multiplication():
    doc = Document()
    node = add_equation(doc.add_paragraph(), "Cm=max[0.4,0.6+0.4(M1/M2)]")
    assert "0.4 · " in text(node)
    assert len(list(node.iter(qn("m:sSub")))) == 3
    fraction = next(node.iter(qn("m:f")))
    assert text(fraction.find(qn("m:num"))) == "M1"
    assert text(fraction.find(qn("m:den"))) == "M2"


def test_parallel_axis_development_keeps_each_moment_with_its_own_axis():
    doc = Document()
    add_case_substitutions(doc, dict(rows=[
        dict(Operacion="r X [cm]", Sustitucion="11.547"),
        dict(Operacion="r Y [cm]", Sustitucion="8.6603"),
        dict(Operacion="Momento mínimo M3 [tf·m]", Sustitucion="Mmín=Pu×(0.015+0.03×0.4)"),
        dict(Operacion="Momento mínimo M2 [tf·m]", Sustitucion="Mmín=Pu×(0.015+0.03×0.3)"),
    ]), by_axis=True)
    left = [table.cell(0, 0) for table in doc.tables]
    right = [table.cell(0, 1) for table in doc.tables]
    left_math = "".join(value for cell in left for value in cell._tc.xpath(".//m:t/text()"))
    right_math = "".join(value for cell in right for value in cell._tc.xpath(".//m:t/text()"))
    assert "11.547" in left_math and "8.6603" not in left_math
    assert "8.6603" in right_math and "11.547" not in right_math
    assert "Momento mínimo M3" in "".join(cell.text for cell in left)
    assert "Momento mínimo M2" in "".join(cell.text for cell in right)
    assert all(table.rows[0]._tr.xpath("./w:trPr/w:cantSplit") for table in doc.tables)


def test_identical_controls_only_share_development_with_same_recorded_identity():
    doc = Document()
    row = dict(Control="λ X", Story="S1", Unique_Name="C1", Caso="C01", Station=0, Paso="Max",
               Estado="VERIFICADO", Desarrollo="r=10 cm; λ=30; límite en compresión=100")
    add_control_developments(doc, dict(rows=[row, dict(row, Control="λ Y"), dict(row, Station=3)]))
    headings = [p.text for p in doc.paragraphs if p.style.name == "Heading 3"]
    assert len(headings) == 2 and "λ X / λ Y" in headings[0]
