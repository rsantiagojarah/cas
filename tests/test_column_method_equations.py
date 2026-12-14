"""El método de fibras se imprime con ecuaciones editables y conserva sus unidades."""
from docx import Document
from docx.oxml.ns import qn

from axis.reportes.bridge_report_style import configure_document, finalize_document
from axis.reportes.column_fiber_method import method_sections
from axis.reportes.column_method_docx import add_fiber_method
from axis.reportes.column_report_catalog import fiber_method


CATALOG = [dict(algorithm="whitney-e060-v2")]


def math_text(node):
    return "".join(item.text or "" for item in node.iter(qn("m:t")))


def method_document():
    document = Document()
    configure_document(document)
    add_fiber_method(document, CATALOG)
    finalize_document(document)
    return document


def test_method_has_native_equations_instead_of_plain_assignments():
    document = method_document()
    equations = document.element.xpath(".//m:oMath")
    expected = sum(len(item["equations"]) for item in method_sections(CATALOG))
    assert len(equations) == expected == 13
    text = "\n".join(p.text for p in document.paragraphs)
    assert "P0=" not in text and "φ=max" not in text and "σc=" not in text
    assert all("=" not in item["text"] for item in method_sections(CATALOG))
    assert "[tf]" in text and "[kgf]" in text and "[kgf/cm²]" in text


def test_pure_compression_expression_has_a_true_fraction_and_primed_subscript():
    document = method_document()
    equation = next(node for node in document.element.xpath(".//m:oMath") if math_text(node).startswith("P0 ="))
    fractions = list(equation.iter(qn("m:f")))
    assert len(fractions) == 1
    assert math_text(fractions[0].find(qn("m:den"))) == "1000"
    numerator = math_text(fractions[0].find(qn("m:num")))
    assert "0.85" in numerator and "Ag" in numerator and "As" in numerator and "fy" in numerator
    subscripts = list(equation.iter(qn("m:sSub")))
    assert any(math_text(node.find(qn("m:e"))) == "f’" and math_text(node.find(qn("m:sub"))) == "c" for node in subscripts)


def test_reduction_expression_has_both_nested_fractions():
    document = method_document()
    equation = next(node for node in document.element.xpath(".//m:oMath") if math_text(node).startswith("φ = max"))
    fractions = list(equation.iter(qn("m:f")))
    assert len(fractions) == 2
    assert math_text(fractions[0].find(qn("m:num"))) == "0.9"
    assert math_text(fractions[1].find(qn("m:den"))) == "L"
    assert "Pn" in math_text(fractions[1].find(qn("m:num")))


def test_compression_limit_and_moments_keep_their_signs_and_units():
    document = method_document()
    text = "\n".join(p.text for p in document.paragraphs)
    equations = [math_text(node) for node in document.element.xpath(".//m:oMath")]
    assert any(value.startswith("P =") and "−ΣF" in value for value in equations)
    assert any(value.startswith("M2 =") and "−Σ" in value for value in equations)
    assert any(value.startswith("M3 =") and "−Σ" not in value for value in equations)
    assert any("0.8" in value and "0.7" in value and "P0" in value for value in equations)
    assert "negativa en compresión [tf]" in text and "positiva en esta expresión [kgf]" in text


def test_unknown_surface_algorithm_does_not_claim_the_fiber_law():
    sections = method_sections([dict(algorithm="assigned-etabs")])
    assert not any(section["equations"] for section in sections)
    assert isinstance(fiber_method(CATALOG), list)
    assert all(isinstance(paragraph, str) for paragraph in fiber_method(CATALOG))
