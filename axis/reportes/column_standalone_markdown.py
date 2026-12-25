"""La memoria Markdown contiene los mismos datos esenciales que la memoria Word."""
from pathlib import Path

from axis.reportes.column_report_sections import table
from axis.reportes.column_report_audit import number_text


def render_autonomous_markdown(report, annex, images, render_table):
    body = report["autonomous"]
    parts = [f"# {report['title']}", *report["paragraphs"], render_table(body["metadata"]),
             render_table(report["criteria"]), render_table(report["cases"]), "## MÉTODO DE OBTENCIÓN DE RESISTENCIAS", *body["method"]]

    def add(title, rows, columns):
        parts.append(render_table(table(title, rows, columns)))

    for item in body["catalog"]:
        parts.append(f"## {item['type']} — {item['name']}")
        if item.get("image"):
            parts.append(f"![Sección y armado]({Path(item['image']).name})")
        add("Geometría y materiales", item["parameters"], (("Parametro", "Parámetro"), ("Valor", "Valor")))
        add("Barras longitudinales", item["bars"], (("Barra", "Barra"), ("x", "x [cm]"), ("y", "y [cm]"),
                                                 ("Diametro", "Ø [mm]"), ("Area", "As [cm²]")))
        add("Contornos de concreto", item["contours"], (("Contorno", "Contorno"), ("Coordenadas", "Vértices (x,y) [cm]")))
        precision = [dict(row, Tolerancia=number_text(row["Tolerancia"]), Error=number_text(row["Error"])) for row in item["accuracy"]]
        add("Precisión de superficies", precision, (("Superficie", "Superficie"), ("Tolerancia", "Tolerancia"),
                                                         ("Error", "Error estimado"), ("Estado", "Resultado")))
    parts.extend(render_table(s) for s in (body["stability"], body["controls"], body["control_equations"]))
    add("Sustituciones de estabilidad global", body["q_equations"], (("Operacion", "Control"), ("Sustitucion", "Sustitución")))
    from axis.reportes.column_report_case import case_content

    for item in body["cases"]:
        parts.append(f"## Caso gobernante — {item['section']}")
        parts.extend(part["text"] if part["kind"] == "paragraph" else render_table(part) for part in case_content(item))
    parts.extend(render_table(s) for s in [body["axes"], *body["matrices"], body["summary"]])
    if body.get("shear"):
        parts.append("## DISEÑO Y VERIFICACIÓN POR CORTANTE")
        parts.extend(render_table(section) for section in body["shear"]["tables"])
    if report["issues"]["rows"]:
        add("CONTROLES SIN CONFORMIDAD", report["issues"]["rows"],
            (("Story", "Piso"), ("Unique_Name", "Col."), ("Paso", "Control"),
             ("Estado", "Resultado"), ("Motivo", "Condición de evaluación")))
    for name, image in images or []:
        parts.append(f"## Superficie de interacción — {name}\n\n![{name}]({Path(image).name})")
    if annex:
        parts.append("## ANEXOS DE CÁLCULO\n\n" + "\n".join(f"- [{name}]({target})" for name, target in annex["links"]))
    return "\n\n".join(parts) + "\n"
