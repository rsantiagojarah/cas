"""Tablas de cortante desde resultados guardados; no consulta ni recalcula resistencias."""
from collections import defaultdict
from axis.columnas.validation import key
from axis.reportes.column_report_records import display, finite
from axis.reportes.column_report_sections import table


def shear_content(data):
    rows = data.get("tables", {}).get("cortante", [])
    if not rows:
        return None
    by_axis, by_column, cases = defaultdict(list), defaultdict(list), {}
    for row in rows:
        by_axis[(*key(row), row["Axis"])].append(row)
        by_column[key(row)].append(row)
        if row.get("Ratio") is not None:
            geometry = row.get("Geometry", {})
            group = (row.get("Section"), row.get("Rule"), row.get("fyt_Used"),
                     *(geometry.get(field) for field in ("h2", "h3", "d2", "d3", "cover_cm")))
            if group not in cases or finite(row["Ratio"]) > finite(cases[group]["Ratio"]):
                cases[group] = row
    demands = []
    for (story, name, axis), records in by_axis.items():
        worst = max(records, key=lambda row: finite(row.get("Ratio")))
        demands.append(dict(worst, Location=f"{story} / {name}", Axis=f"V{axis}",
                            Zone="Extremos" if worst.get("Zone") == "End" else "Central"))
    reinforcement = []
    for identity, records in by_column.items():
        first = next((row for row in records if row.get("Diameter_mm")), records[0])
        spacing = {row.get("Zone"): row.get("Spacing_cm") for row in records}
        legs = {row["Axis"]: row.get("Legs") for row in records}
        labels = {axis: str(int(value)) if value is not None else "—" for axis, value in legs.items()}
        reinforcement.append(dict(Location=f"{identity[0]} / {identity[1]}", Diameter=first.get("Diameter_mm"),
                                  Legs=f"{labels.get(2, '—')} / {labels.get(3, '—')}", End=spacing.get("End"),
                                  Mid=spacing.get("Mid"), Lo=first.get("Lo_cm"),
                                  Mode="Diseñado" if first.get("Mode") == "design" else "Verificado",
                                  Estado=next((row["Estado"] for row in data["tables"]["resumen_cortante"] if key(row) == identity),
                                              "SIN VERIFICAR")))
    tables = [table("Cortantes gobernantes por columna y eje local", demands,
                    (("Location", "Piso / columna"), ("Axis", "Eje"), ("Zone", "Zona"), ("Vu_Design", "Vu [tf]"),
                     ("Vc", "Vc [tf]"), ("Vs_Credited", "Vs [tf]"), ("Phi_Vn", "φVn [tf]"),
                     ("Ratio", "Vu/φVn"), ("Estado", "Resultado"))),
              table("Estribos por columna y piso", reinforcement,
                    (("Location", "Piso / columna"), ("Diameter", "Ø [mm]"), ("Legs", "Ramas 2 / 3"),
                     ("End", "s ext. [cm]"), ("Mid", "s cent. [cm]"), ("Lo", "Lo [cm]"), ("Estado", "Resultado"))),
              table("Resultado conjunto de flexocompresión y cortante", data["tables"].get("resumen_diseno", []),
                    (("Story", "Piso"), ("Unique_Name", "Columna"), ("Flexocompresion", "Flexocompresión"),
                     ("Cortante", "Cortante"), ("Estado", "Resultado")))]
    tables[0]["widths"] = [2, .55, 1, .85, .85, .85, .85, .9, 1.5]
    tables[1]["widths"] = [2, .8, 1, 1, 1, 1, 1.5]
    return dict(tables=tables, cases=list(cases.values()), systems=data["inputs"]["shear"]["systems"])
