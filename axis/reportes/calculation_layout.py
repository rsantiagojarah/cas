"""Desarrollos de cálculo en párrafos y ecuaciones, siguiendo la memoria de puente."""
import re
from itertools import zip_longest

from docx.oxml import OxmlElement
from docx.shared import Cm, Pt

from axis.reportes.column_formula_legends import add_column_equation
from axis.reportes.math_syntax import split_top


def calculation_parts(text):
    """Separa los pasos impresos sin partir paréntesis ni evaluar expresiones."""
    text = re.sub(r"\. (?=M[23]CAD=|Criterio:|Intersección radial:)", "; ", str(text))
    depth, start, parts = 0, 0, []
    for index, char in enumerate(str(text)):
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        if char == ";" and depth == 0:
            parts.append(str(text)[start:index].strip())
            start = index + 1
    parts.append(str(text)[start:].strip())
    return [part for part in parts if part]


def add_mathematical_steps(doc, text, *, label="", compact=False, legends=True):
    def equation(paragraph, expression):
        if legends:
            add_column_equation(doc, paragraph, expression, label=label, size=10.5 if compact else 11)
        else:
            from axis.reportes.bridge_report_style import reference_equation

            reference_equation(paragraph, expression)
    prefix = variable_for(label)
    unit = re.search(r"\[([^]]+)\]", label) if prefix else None
    for index, part in enumerate(calculation_parts(text)):
        part = re.sub(r"(=\s*1)(?:\s*=\s*1)+(?=\s|$)", r"\1", part).strip().rstrip(".")
        context = ""
        if ":" in part and not part.startswith("("):
            context, part = part.split(":", 1)
            part = part.strip()
            if any(symbol in context for symbol in "=≤≥<>"):
                equation(doc.add_paragraph(), context)
                doc.add_paragraph(part.strip().rstrip(".") + ".")
                continue
            if "=" not in part and not any(op in part for op in "≤≥<>"):
                doc.add_paragraph(context.strip() + ": " + part.strip() + ".")
                continue
        if "antes de δ" in part:
            part = part.replace("antes de δ", "").strip()
        if re.match(r"(?:límite|omitir|consideración|aplicación)", part, re.I):
            doc.add_paragraph(part.replace("=", ": ", 1).capitalize() + ".")
            continue
        if not any(symbol in part for symbol in "=≤≥<>√") and not re.search(r"\d", part):
            doc.add_paragraph(part + ".")
            continue
        if "e mínima adoptada [m]" in part:
            part = part.replace("e mínima adoptada [m]", "e_min") + " m"
        part = part.replace("δ adoptado", "δ_adop")
        if index == 0 and prefix and label.startswith("Cm"):
            part = re.sub(r"^Cm(?=\s*=)", lambda _: prefix, part)
        if context:
            paragraph = doc.add_paragraph(context.strip() + ".")
            paragraph.paragraph_format.keep_with_next = True
        if index == 0 and prefix:
            equality = split_top(part, "=≤≥<>")
            lhs = equality[0] if equality else ""
            if not re.fullmatch(r"[A-Za-zα-ωΑ-Ω]+(?:_(?:\{[^}]+\}|[A-Za-z0-9]+))?", lhs):
                part = prefix + " = " + part
        if unit and index == 0 and not part.endswith(unit[1]):
            part += " " + unit[1]
        paragraph = doc.add_paragraph()
        if compact:
            paragraph.paragraph_format.space_after = Pt(2)
        equation(paragraph, part)


def variable_for(label):
    if label == "βd":
        return "β_d"
    match = re.match(r"(r|λ|Cm|EI|Pc|δ) ([XY])", label)
    if match:
        base, axis = match.groups()
        if base in ("Cm", "Pc"):
            return base[0] + "_{" + base[1] + "," + axis + "}"
        return base + "_{" + axis + "}"
    return ""


def add_control_developments(doc, section):
    names = {"λ": "Radio de giro y esbeltez", "Cm": "Factor de distribución de momentos",
             "δ": "Magnificación de momentos", "Mmín": "Momento mínimo de diseño"}
    doc.add_heading("Desarrollo de los controles gobernantes", level=2)
    groups = {}
    for row in section["rows"]:
        signature = tuple(row.get(field) for field in ("Story", "Unique_Name", "Caso", "Station", "Paso", "Estado", "Desarrollo"))
        groups.setdefault(signature, []).append(row)
    for group in groups.values():
        row = group[0]
        control = " / ".join(item["Control"] for item in group)
        category = next((name for prefix, name in names.items() if control.startswith(prefix)), control)
        doc.add_heading(f"{category} — {control}", level=3)
        metadata = f"Piso: {row.get('Story', '—')}; columna: {row.get('Unique_Name', '—')}"
        if row.get("Combinacion"):
            metadata += "; " + row["Combinacion"]
        paragraph = doc.add_paragraph(metadata)
        paragraph.paragraph_format.keep_with_next = True
        add_mathematical_steps(doc, row["Desarrollo"], label=control, compact=True)


def add_case_substitutions(doc, section, *, by_axis=False):
    doc.add_heading("Parámetros y resultados — desarrollo numérico", level=3)
    if by_axis:
        selected = {axis: [] for axis in ("X", "Y")}
        for row in section["rows"]:
            label = row["Operacion"]
            axis = next((axis for axis, moment in (("X", "M3"), ("Y", "M2"))
                         if re.search(r" " + axis + r"(?:\s*\[|$)", label) or label.startswith("Momento mínimo " + moment)), None)
            if axis:
                selected[axis].append(row)
            else:
                add_mathematical_steps(doc, row["Sustitucion"], label=label, compact=True)
        for index, pair in enumerate(zip_longest(selected["X"], selected["Y"])):
            if index:
                separator = doc.add_paragraph()
                separator.paragraph_format.space_before = separator.paragraph_format.space_after = Pt(0)
                separator.paragraph_format.line_spacing = Pt(1)
            panel = doc.add_table(rows=1, cols=2)
            panel.autofit = False
            row = panel.rows[0]
            row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
            for column, cell, axis, operation in zip(panel.columns, row.cells, selected, pair):
                column.width = cell.width = Cm(8.9)
                if not index:
                    cell.paragraphs[0].add_run(f"Eje {axis} — " + ("M3" if axis == "X" else "M2")).bold = True
                if operation is None:
                    cell.add_paragraph("NO REGISTRADO")
                else:
                    first = cell.paragraphs[0]._p
                    substitution_rows(cell, [operation])
                    if index:
                        cell._tc.remove(first)
        return
    substitution_rows(doc, section["rows"])


def substitution_rows(doc, rows):
    for row in rows:
        label, expression = row["Operacion"], row["Sustitucion"]
        if not variable_for(label):
            paragraph = doc.add_paragraph()
            paragraph.add_run(label + ":").bold = True
            paragraph.paragraph_format.keep_with_next = True
        add_mathematical_steps(doc, expression, label=label, compact=True)
