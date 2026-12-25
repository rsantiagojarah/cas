"""Tablas del mismo resultado ajustadas al ancho de 158 mm del reporte de referencia."""
import re

from axis.columnas.validation import key
from axis.reportes.column_report_review import (
    case_parameters, demand_matrix, engineering_text, ordered_cases, stability_matrix, value_text,
)
from axis.reportes.column_report_records import display
from axis.reportes.column_report_sections import table


def template_criteria(report):
    rows = []
    prose = {"Convención axial": "ETABS: compresión negativa. Superficies: compresión positiva.",
             "Ejes de flexión": "M2: eje local 2. M3: eje local 3. Magnificación X: M3. Magnificación Y: M2."}
    for row in report["criteria"]["rows"]:
        name = row["Criterio"]
        if name == "Norma de diseño" or name.startswith("Fracción sostenida") or name in prose:
            rows.append(dict(row, Expresion=prose.get(name, row["Expresion"])))
    return dict(report["criteria"], rows=rows)


def template_matrices(body):
    demand = demand_matrix(body)
    rows = [dict(row) for row in demand["rows"]]
    for row in rows:
        row["Comprobacion"] = display(row.get("Ratio"), "Ratio") + "\n" + row["Estado"]
    rows = ordered_members(rows)
    demand.update(rows=rows, columns=[column for column in demand["columns"] if column[0] not in ("Ratio", "Estado")]
                  + [("Comprobacion", "η radial / resultado")], widths=[1.15, 1.2, .7, .7, .7, 1, 1.25])
    stability = stability_matrix(body)
    stability["rows"] = ordered_members(stability["rows"])
    stability["widths"] = [1.1, .65, .65, 1.85, 1.85, 1.15]
    cases = ordered_cases(body["cases"])
    if cases:
        source = cases[0]["source"]
        demand["emphasize_rows"] = [i for i, row in enumerate(rows)
                                    if key(row) == key(source)]
    return demand, stability


def template_axes(body):
    stories = {row["Story"] for row in body["matrices"][0]["rows"]}
    rows = [dict(row, Desplazamientos=f"{value_text(row['Origen2'])} / {value_text(row['Origen3'])}",
                 Miembros=row["Estado"] + "\n" + membership_text(row, stories)) for row in body["axes"]["rows"]]
    result = table("5.1 Correspondencia de ejes ETABS–CAD", rows,
                   (("Tipo", "Tipo"), ("Giro", "θ [°]"), ("Desplazamientos", "d2 / d3 [m]"),
                    ("Global2", "+2 ETABS (X,Y,Z)"), ("Global3", "+3 ETABS (X,Y,Z)"), ("Miembros", "Piso: columna / ejes CAD")))
    result["widths"] = [.6, .6, .9, 1.2, 1.2, 3]
    return result


def natural_identifier(name):
    return [int(part) if part.isdecimal() else part.casefold() for part in re.split(r"(\d+)", str(name))]


def ordered_members(rows):
    stories = {story: index for index, story in enumerate(dict.fromkeys(row["Story"] for row in rows))}
    return sorted(rows, key=lambda row: (stories[row["Story"]], natural_identifier(row["Unique_Name"])))


def membership_text(row, stories):
    groups = {}
    for member in row.get("Members", []):
        story, separator, name = member.rpartition(": ")
        if not separator or story not in stories:
            return row["Columnas"]
        groups.setdefault(story, []).append(name)
    return "; ".join(story + ": " + ", ".join(sorted(names, key=natural_identifier)) for story, names in groups.items()) or row["Columnas"]


def template_case_parameters(item):
    section = case_parameters(item)
    for row in section["rows"]:
        if row["Parametro"] in ("EI", "Pc"):
            for axis in ("X", "Y"):
                row[axis] = engineering_text(item["delta"].get(row["Parametro"] + "_" + axis))
    return dict(section, heading_level=3, widths=[2.4, .9, 1.8, 1.8])
