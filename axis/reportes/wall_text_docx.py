"""Ajusta únicamente el ancho de tablas ASCII sin cambiar el estilo histórico."""

from copy import deepcopy
import math
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


def text_segments(text):
    segments = []
    for line in text.splitlines(keepends=True):
        grid = line.startswith(("+", "|"))
        if segments and segments[-1][0] == grid:
            segments[-1][1] += line
        else:
            segments.append([grid, line])
    return segments


def fit_ascii_grids(path):
    """Conserva Consolas 9 y comprime horizontalmente solo las tablas que no caben."""
    doc = Document(path)
    section = doc.sections[0]
    width = (section.page_width - section.left_margin - section.right_margin) / 12700
    changed = False
    for paragraph in doc.paragraphs:
        if not paragraph.runs or paragraph.runs[0].font.name != "Consolas":
            continue
        segments = text_segments(paragraph.text)
        properties = deepcopy(paragraph.runs[0]._r.rPr)
        size = paragraph.runs[0].font.size.pt
        paragraph.clear()
        for grid, text in segments:
            run = paragraph.add_run(text)
            run._r.insert(0, deepcopy(properties))
            columns = max(map(len, text.splitlines()), default=0)
            scale = min(100, math.floor((width - size) / (columns * size * 0.55) * 100)) if grid and columns else 100
            if scale < 100:
                element = OxmlElement("w:w")
                element.set(qn("w:val"), str(scale))
                run._r.get_or_add_rPr().append(element)
        changed = True
    if changed:
        doc.save(path)
