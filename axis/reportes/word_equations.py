"""Ecuaciones Word nativas: fracciones, raíces, potencias y subíndices editables."""
import re

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

from axis.reportes.math_syntax import mathematical_text, split_top, whole_group


def math_run(value, size):
    run = OxmlElement("m:r")
    properties = OxmlElement("m:rPr")
    style = OxmlElement("m:sty")
    style.set(qn("m:val"), "p")
    properties.append(style)
    run.append(properties)
    word = OxmlElement("w:rPr")
    fonts = OxmlElement("w:rFonts")
    fonts.set(qn("w:ascii"), "Cambria Math")
    fonts.set(qn("w:hAnsi"), "Cambria Math")
    font_size = OxmlElement("w:sz")
    font_size.set(qn("w:val"), str(round(size * 2)))
    word.extend((fonts, font_size))
    run.append(word)
    text = OxmlElement("m:t")
    text.set(qn("xml:space"), "preserve")
    text.text = str(value)
    run.append(text)
    return run


def child_expression(tag, text, size):
    node = OxmlElement(tag)
    append_expression(node, text, size)
    return node


def append_expression(parent, expression, size=11):
    expression = expression.strip()
    if not expression:
        return
    for operators in ("=≤≥<>,", "+−", "·/"):
        split = split_top(expression, operators, last=operators == "·/")
        if split:
            left, operator, right = split
            if operator == "/":
                fraction = OxmlElement("m:f")
                fraction.extend((child_expression("m:num", left, size), child_expression("m:den", right, size)))
                parent.append(fraction)
            else:
                append_expression(parent, left, size)
                parent.append(math_run(f" {operator} ", size))
                append_expression(parent, right, size)
            return
    if whole_group(expression):
        if expression[0] == "{":
            append_expression(parent, expression[1:-1], size)
        else:
            delimiter = OxmlElement("m:d")
            properties = OxmlElement("m:dPr")
            for tag, value in (("m:begChr", expression[0]), ("m:endChr", expression[-1])):
                node = OxmlElement(tag)
                node.set(qn("m:val"), value)
                properties.append(node)
            delimiter.extend((properties, child_expression("m:e", expression[1:-1], size)))
            parent.append(delimiter)
        return
    if expression.startswith("√"):
        value = expression[1:].strip()
        if whole_group(value):
            value = value[1:-1]
        radical = OxmlElement("m:rad")
        properties = OxmlElement("m:radPr")
        hidden = OxmlElement("m:degHide")
        hidden.set(qn("m:val"), "1")
        properties.append(hidden)
        radical.extend((properties, OxmlElement("m:deg"), child_expression("m:e", value, size)))
        parent.append(radical)
        return
    power = split_top(expression, "^")
    if power:
        base, _, exponent = power
        if exponent.startswith("{"):
            end = exponent.find("}") + 1
        else:
            match = re.match(r"[+−]?\d+(?:\.\d+)?|[A-Za-z0-9]+", exponent)
            end = match.end() if match else len(exponent)
        suffix, exponent = exponent[end:], exponent[:end]
        node = OxmlElement("m:sSup")
        node.extend((child_expression("m:e", base, size), child_expression("m:sup", exponent, size)))
        parent.append(node)
        if suffix:
            parent.append(math_run(suffix, size))
        return
    match = re.match(r"([A-Za-zα-ωΑ-Ω]+)([\[(].*[\])])$", expression)
    if match and whole_group(match[2]):
        parent.append(math_run(match[1], size))
        append_expression(parent, match[2], size)
        return
    position = 0
    for match in re.finditer(r"([A-Za-zα-ωΑ-Ω]+[’']?)_(?:\{([^{}]+)\}|([A-Za-z0-9]+))", expression):
        if match.start() > position:
            parent.append(math_run(expression[position:match.start()], size))
        node = OxmlElement("m:sSub")
        node.extend((child_expression("m:e", match[1], size), child_expression("m:sub", match[2] or match[3], size)))
        parent.append(node)
        position = match.end()
    if position < len(expression):
        parent.append(math_run(expression[position:], size))


def add_equation(paragraph, expression, *, size=11, display=True):
    math = OxmlElement("m:oMath")
    append_expression(math, mathematical_text(expression), size)
    if display:
        wrapper = OxmlElement("m:oMathPara")
        properties = OxmlElement("m:oMathParaPr")
        align = OxmlElement("m:jc")
        align.set(qn("m:val"), "center")
        properties.append(align)
        wrapper.extend((properties, math))
        paragraph._p.append(wrapper)
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    else:
        paragraph._p.append(math)
    paragraph.paragraph_format.space_before = Pt(3)
    paragraph.paragraph_format.space_after = Pt(5)
    paragraph.paragraph_format.line_spacing = 1.1
    return math
