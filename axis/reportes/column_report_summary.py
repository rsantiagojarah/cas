"""Matriz, propiedades agrupadas y excepciones con referencias a resultados guardados."""
from collections import defaultdict

from axis.columnas.validation import key
from axis.reportes.column_report_records import finite, grouped, referenced, state_of
from axis.reportes.column_design_text import LAYOUT


def property_groups(data):
    assignments = {str(r["Unique_Name"]).upper(): r for r in data["inputs"].get("col_asignaciones", [])}
    fields = ("h2", "h3", "Ag", "Ix", "Iy", "fc", "fy", "Ec")
    groups, mapping = {}, []
    for row in referenced(data, "props"):
        assignment = assignments.get(key(row)[1], {})
        section = assignment.get("Diagrama_Ultimo") or assignment.get("Diagrama_Nominal") or "Sin sección"
        signature = (section, *(str(row.get(name, "")) for name in fields))
        if signature not in groups:
            groups[signature] = {"Tipo": f"T{len(groups)+1:02}", "Seccion": section, "Cantidad": 0,
                                 **{f: row.get(f) for f in fields}, "Refs": []}
        group = groups[signature]
        group["Cantidad"] += 1
        group["Refs"].append(row["Ref"])
        mapping.append({"Story": row["Story"], "Unique_Name": row["Unique_Name"], "Tipo": group["Tipo"], "Ref": row["Ref"]})
    return list(groups.values()), mapping


def verification_matrix(data, mapping):
    props = {key(r): r for r in mapping}
    summary = {key(r): r for r in referenced(data, "resumen_pm")}
    stages = {name: grouped(referenced(data, name)) for name in ("segundo_orden", "delta", "verificacion_pm")}
    q = defaultdict(list)
    for row in referenced(data, "q"):
        q[row.get("Story")].append(row)
    result = []
    columns = sorted(set(props) | set(summary) | set(stages["verificacion_pm"]))
    for column in columns:
        saved = summary.get(column, {})
        stability = q.get(column[0], [])
        classification = "/".join(str(r.get("Classification", "SIN VERIFICAR")) for r in stability)
        result.append({"Story": column[0], "Unique_Name": column[1], "Tipo": props.get(column, {}).get("Tipo"),
                       "Q_X": next((r.get("Q") for r in stability if r.get("Direction") == "X"), None),
                       "Q_Y": next((r.get("Q") for r in stability if r.get("Direction") == "Y"), None),
                       "Q": classification or "SIN VERIFICAR", "Esbeltez": state_of(stages["segundo_orden"].get(column, [])),
                       "Magnificacion": state_of(stages["delta"].get(column, [])), "Ratio_Max": saved.get("Ratio_Max"),
                       "Estado": saved.get("Estado", "SIN VERIFICAR"), "Ref": saved.get("Ref", "")})
    return result


def issues(data):
    groups = {}
    for stage in data["tables"]:
        for row in referenced(data, stage):
            state = row.get("Estado")
            if state not in ("NO CUMPLE", "SIN VERIFICAR"):
                continue
            reason = row.get("Motivo") or ("Demanda P-M fuera de la capacidad de diseño." if state == "NO CUMPLE"
                                           else "Control pendiente; revisar datos y precisión en el anexo.")
            identity = (stage, *key(row), state, reason)
            record = groups.setdefault(identity, dict(Paso=stage, Story=row.get("Story", ""),
                                       Unique_Name=row.get("Unique_Name", ""), Estado=state, Motivo=reason, Refs=[]))
            record["Refs"].append(row["Ref"])
    return [dict(row, Cantidad=len(row["Refs"]), Referencias=", ".join(row["Refs"][:3]) + ("…" if len(row["Refs"]) > 3 else ""))
            for row in groups.values()]


def control_details(data, governing):
    """Sustituciones con entradas y salidas guardadas; no vuelve a ejecutar ninguna fórmula."""
    result = []
    selectors = {"q": (("Q",), ("Pu", "Vus", "Drift_R", "Q", "Classification")),
                 "segundo_orden": (("(k*lu)/r",), ("k", "lu", "I", "r", "(k*lu)/r", "34-12(M1/M2)", "Ignorar_2do_Orden")),
                 "cm": (("Cm_X", "Cm_Y"), ("M1_X", "M2_X", "Cm_X", "M1_Y", "M2_Y", "Cm_Y")),
                 "bd": (("Bd",), ("Pu_total_tf", "Pu_sost_tf", "Bd", "Bd_Source")),
                 "delta": (("Delta_X", "Delta_Y"), ("Pu", "Bd", "EI_X", "Pc_X", "Cm_X", "Delta_X",
                                                      "EI_Y", "Pc_Y", "Cm_Y", "Delta_Y")),
                 "esfuerzos_finales": (("M2_Min_tf_m", "M3_Min_tf_m"),
                                        ("P", "ETABS_M2", "ETABS_M3", "M2_Min_tf_m", "M3_Min_tf_m", "M2", "M3"))}
    for stage, (metrics, fields) in selectors.items():
        rows = referenced(data, stage)
        for metric in metrics:
            if rows and any(finite(r.get(metric)) > -float("inf") for r in rows):
                row = max(rows, key=lambda r: finite(r.get(metric)))
                if any(item["Ref"] == row["Ref"] for item in result):
                    continue
                result.append(dict(Paso=stage, Ref=row["Ref"], Story=row.get("Story"), Unique_Name=row.get("Unique_Name"),
                                   Datos={field: row.get(field) for field in fields}, Source=row))
    if governing:
        row = max(governing, key=lambda r: finite(r.get("Ratio")))
        result.append(dict(Paso="verificacion_pm", Ref=row["Ref"], Story=row.get("Story"), Unique_Name=row.get("Unique_Name"),
                           Datos={f: row.get(f) for f in ("Pu", "M2", "M3", "Cap_Ultima", "Ratio", "Metodo", "Estado")}, Source=row))
    for item in result:
        item["title"] = "Caso crítico: " + LAYOUT[item["Paso"]][0]
    return result
