"""Contenido autónomo: alcance, controles, fichas y cadenas de cálculo guardadas."""
from collections import Counter
from datetime import datetime

from axis.columnas.validation import key
from axis.reportes.column_report_records import case_names, finite, grouped, pm_governing, state_of
from axis.reportes.column_report_summary import property_groups
from axis.reportes.column_report_sections import table
from axis.reportes.column_report_catalog import fiber_method, section_catalog
from axis.reportes.column_report_audit import governing_controls, worked_cases, number_text


def autonomous_body(data):
    tables, inputs = data["tables"], data["inputs"]
    types, mapping = property_groups(data)
    catalog = section_catalog(data, types)
    cases = case_names(data)
    imported = inputs.get("col_esfuerzos", [])
    pm = tables.get("verificacion_pm", [])
    evaluated = sum(row.get("Estado") in ("CUMPLE", "NO CUMPLE") and row.get("Ratio") is not None for row in pm)
    info = [("Fecha de emisión", datetime.now().astimezone().strftime("%d/%m/%Y %H:%M %z")),
            ("Objeto", "Verificación de estabilidad, esbeltez, magnificación y flexocompresión biaxial de columnas"),
            ("Pisos", ", ".join(dict.fromkeys(str(r.get("Story", "")) for r in tables.get("props", [])))),
            ("Tipos de sección", str(len(types))), ("Filas de esfuerzos importadas", str(len(imported))),
            ("Filas P–M2–M3 evaluadas", f"{evaluated} / {len(pm)}"),
            ("Hipótesis P–M2–M3 comprobadas", str(sum(len(row.get("Design_Cases", [])) for row in pm))),
            ("Unidades", "Fuerzas: tf; momentos: tf·m; sección: cm; tensiones: kgf/cm²"),
            ("Tratamiento Max/Min", "Vértices de la envolvente biaxial; hipótesis de diseño sin atribuir simultaneidad física"),
            ("Momentos nulos", "Ambos sentidos cuando corresponde aplicar el momento mínimo")]
    r = inputs.get("col_factor_r", [])
    if r:
        info.append(("Factores R de deriva X / Y", f"{r[0].get('R_X', '—')} / {r[0].get('R_Y', '—')}"))
    statuses = Counter(row.get("Estado", "SIN VERIFICAR") for row in tables.get("resumen_pm", []))
    summary = table("RESULTADO GENERAL", [dict(Estado=s, Cantidad=n) for s, n in statuses.items()],
                    (("Estado", "Resultado"), ("Cantidad", "Columnas")))
    controls = governing_controls(data)
    for row in controls:
        row["Ubicacion"] = f"{row['Story']} / {row['Unique_Name']}"
        row["Combinacion"] = (cases.get(row["Caso"], row["Caso"]) or "Envolvente de extremos")
        if row.get("Station") is not None:
            row["Combinacion"] += f"; s={number_text(row['Station'])} m; {row.get('Paso') or ''}"
    q_columns = (("Story", "Piso"), ("Direction", "Eje"), ("Selected_Case", "Combinación"),
                 ("Pu", "ΣPu [tf]"), ("Vus", "Vus [tf]"), ("Drift_R", "Δ/h"), ("Q", "Q"), ("Classification", "Clasificación"))
    q_rows = [dict(row, Selected_Case=cases.get(row.get("Selected_Case"), row.get("Selected_Case"))) for row in tables.get("q", [])]
    matrices = result_matrices(data, mapping, cases)
    from axis.reportes.column_shear_report import shear_content

    shear = shear_content(data)
    if shear is not None:
        info[1] = ("Objeto", "Verificación de estabilidad, flexocompresión biaxial y diseño/verificación por cortante de columnas")
        counts = Counter(row["Estado"] for row in tables["resumen_diseno"])
        summary["rows"] = [dict(Estado=state, Cantidad=count) for state, count in counts.items()]
    return dict(metadata=table("DATOS GENERALES Y ALCANCE", [dict(Parametro=k, Valor=v) for k, v in info],
                               (("Parametro", "Parámetro"), ("Valor", "Valor"))), catalog=catalog, method=fiber_method(catalog),
                controls=table("VALORES GOBERNANTES POR CONTROL", controls,
                               (("Control", "Control"), ("Ubicacion", "Piso / columna"), ("Combinacion", "Caso y estación"),
                                ("Valor", "Valor"), ("Estado", "Resultado"))),
                stability=table("ESTABILIDAD GLOBAL POR PISO", q_rows, q_columns), matrices=matrices,
                axes=axis_correspondence(data, mapping),
                cases=worked_cases(data), summary=summary, shear=shear, q_equations=q_substitutions(tables.get("q", [])),
                control_equations=table("DESARROLLO DE LOS CONTROLES GOBERNANTES", controls,
                                        (("Control", "Control"), ("Ubicacion", "Piso / columna"),
                                         ("Desarrollo", "Sustitución y resultado"))))


def result_matrices(data, mapping, cases):
    tables = data["tables"]
    type_map = {key(row): row["Tipo"] for row in mapping}
    governing = {key(row): row for row in pm_governing(data)}
    summaries = {key(row): row for row in tables.get("resumen_pm", [])}
    columns = sorted(set(type_map) | set(governing) | set(summaries))
    demand_rows = []
    for column in columns:
        row = governing.get(column, {})
        case = cases.get(row.get("Load_Case"), row.get("Load_Case", ""))
        step = str(row.get("Step_Type", "")) + " " + str(row.get("Step_Number", ""))
        demand_rows.append(dict(row, Story=column[0], Unique_Name=column[1], Tipo=type_map.get(column),
                                Caso=(case + "\n" + step.strip()).strip(), Estado=summaries.get(column, {}).get("Estado", "SIN VERIFICAR")))
    load_columns = (("Story", "Piso"), ("Unique_Name", "Col."), ("Tipo", "Tipo"), ("Caso", "Comb. y paso"),
                    ("Station", "Est. [m]"), ("Pu", "Pu [tf]"), ("M2", "M2 [tf·m]"), ("M3", "M3 [tf·m]"))
    ratio_columns = (("Story", "Piso"), ("Unique_Name", "Col."), ("Cap_Ultima", "M a Pu constante [tf·m]"),
                     ("Ratio", "η radial ≤1"), ("Estado", "Resultado"))
    stability = grouped(tables.get("segundo_orden", []))
    deltas = grouped(tables.get("delta", []))
    order_rows = []
    for column in columns:
        for direction in ("X", "Y"):
            orders = [r for r in stability.get(column, []) if r.get("Direction") == direction]
            order = orders[0] if len(orders) == 1 else {}
            candidates = deltas.get(column, [])
            factor = max(candidates, key=lambda r: finite(r.get(f"Delta_{direction}")), default={})
            case = cases.get(factor.get("Output_Case"), factor.get("Output_Case", ""))
            order_rows.append(dict(Story=column[0], Unique_Name=column[1], Eje=direction + (" (M3)" if direction == "X" else " (M2)"),
                                   Lambda=order.get("(k*lu)/r"), Delta=factor.get(f"Delta_{direction}"),
                                   Caso=(case + " " + str(factor.get("Step_Type", ""))).strip(), Station=factor.get("Station"),
                                   Estado=state_of(orders + candidates) if orders and candidates else "NO REGISTRADO"))
    return [table("MATRIZ POR COLUMNA Y PISO — DEMANDA GOBERNANTE EN EJES CAD", demand_rows, load_columns),
            table("MATRIZ POR COLUMNA Y PISO — RESISTENCIA Y RESULTADO", demand_rows, ratio_columns),
            table("MATRIZ POR COLUMNA Y EJE — ESBELTEZ Y MAGNIFICACIÓN", order_rows,
                  (("Story", "Piso"), ("Unique_Name", "Col."), ("Eje", "Flexión"), ("Lambda", "klu/r"),
                   ("Delta", "δ máx."), ("Caso", "Comb. y paso de δ"), ("Station", "Est. [m]"), ("Estado", "Resultado")))]


def q_substitutions(rows):
    selected = []
    for direction in ("X", "Y"):
        group = [row for row in rows if row.get("Direction") == direction]
        if group:
            row = max(group, key=lambda value: finite(value.get("Q")))
            n = number_text
            expression = (f"Q={n(row.get('Pu'))}×{n(row.get('Drift_R'))}/{n(row.get('Vus'))}={n(row.get('Q'))}; "
                          f"límite=0.06; {row.get('Classification', 'NO EVALUADO')}")
            selected.append(dict(Operacion=f"{row.get('Story')} — Q {direction}", Sustitucion=expression))
    return selected


def axis_correspondence(data, mapping):
    inputs = data["inputs"]
    assignments = {str(row["Unique_Name"]).upper(): row for row in inputs.get("col_asignaciones", [])}
    groups = {}
    for member in mapping:
        name = key(member)[1]
        assigned = assignments.get(name, {})
        matrix = inputs.get("axes", {}).get(name, {}).get("matrix", [])
        basis2 = tuple(matrix[index] for index in (1, 4, 7)) if len(matrix) == 9 else ()
        basis3 = tuple(matrix[index] for index in (2, 5, 8)) if len(matrix) == 9 else ()
        confirmed = str(assigned.get("EjesConfirmados", "")).casefold() in ("true", "si", "sí", "1")
        values = tuple(str(assigned.get(field, "")) for field in ("Giro", "Origen2", "Origen3"))
        signature = (member["Tipo"], *values, basis2, basis3, confirmed)
        record = groups.setdefault(signature, dict(Tipo=member["Tipo"], Giro=assigned.get("Giro"),
                                  Origen2=assigned.get("Origen2"), Origen3=assigned.get("Origen3"),
                                  Global2=", ".join(number_text(v) for v in basis2) or "NO REGISTRADO",
                                  Global3=", ".join(number_text(v) for v in basis3) or "NO REGISTRADO",
                                  Estado="CONFIRMADO" if confirmed else "NO CONFIRMADO", Members=[]))
        record["Members"].append(f"{member['Story']}: {member['Unique_Name']}")
    return table("CORRESPONDENCIA DE EJES ETABS–CAD", [dict(row, Columnas="; ".join(row["Members"])) for row in groups.values()],
                 (("Tipo", "Tipo"), ("Giro", "Giro θ [°]"), ("Origen2", "d2 [m]"), ("Origen3", "d3 [m]"),
                  ("Global2", "+2 ETABS (X,Y,Z)"), ("Global3", "+3 ETABS (X,Y,Z)"),
                  ("Estado", "Ejes CAD"), ("Columnas", "Piso: columna")))
