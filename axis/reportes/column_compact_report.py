"""Modelo de memoria compacta y anexos íntegros, construido solo desde la instantánea."""
from collections import Counter
from pathlib import PureWindowsPath

from axis.reportes.column_report_records import case_names, display, referenced
from axis.reportes.column_report_sections import introductory_tables, step_sections, table
from axis.reportes.column_report_summary import control_details, issues, property_groups
from axis.reportes.column_report_parameters import parameter_rows, location_caption
from axis.reportes.column_report_body import autonomous_body


TITLE = "REPORTE DE DISEÑO DE COLUMNAS E.060"


def build_compact_report(data):
    cases = case_names(data)
    stages, governing = step_sections(data, cases)
    summary = data["tables"].get("resumen_diseno", data["tables"].get("resumen_pm", []))
    counts = Counter(r.get("Estado", "SIN VERIFICAR") for r in summary)
    scope = "Todas las estaciones importadas" if data.get("scope") == "all" else "Parcial: Station 0"
    model = data.get("inputs", {}).get("import", {}).get("model", "No identificado")
    policy = data.get("inputs", {}).get("bd", {}).get("policy", {})
    paragraphs = [f"Modelo estructural: {PureWindowsPath(str(model)).stem}.",
                  f"Elementos evaluados: {sum(counts.values())} columnas. Alcance: {scope}.",
                  f"Resultado general: {data.get('state', 'SIN VERIFICAR')}."]
    criteria = [("Norma de diseño", "RNE E.060"),
                ("Convención axial", "P_ETABS<0: compresión; N=−P_ETABS en superficies de interacción"),
                ("Ejes de flexión", "M2: eje local 2; M3: eje local 3; magnificación X=M3, Y=M2"),
                ("Estabilidad de entrepiso", "Q=ΣPu·Δ/(Vus·he); Q≤0.06: entrepiso arriostrado"),
                ("Esbeltez máxima", "klu/r≤100 en compresión"),
                ("Segundo orden", "klu/r≤min[34−12(M1/M2),40]: efectos de esbeltez despreciables"),
                ("Factor Cm", "Cm=max[0.4,0.6+0.4(M1/M2)]; envolventes y extremos nulos: Cm=1"),
                ("Cargas sostenidas", "βd=Pu,sost/Pu,total"),
                ("Rigidez efectiva", "EI=0.4EcIg/(1+βd)"), ("Carga crítica", "Pc=π²EI/(klu)²"),
                ("Magnificación", "δ=max[1,Cm/(1−Pu/(0.75Pc))]"),
                ("Momento mínimo", "Mmín=Pu(0.015+0.03h); h en m, Mmín en tf·m"),
                ("Interacción biaxial", "η=1/t; (tPu,tM2,tM3) pertenece a la superficie de diseño")]
    if policy.get("live_fraction") is not None:
        criteria.append(("Fracción sostenida de carga viva", policy["live_fraction"]))
    if policy.get("case_fractions"):
        criteria.extend((f"Fracción sostenida: {name}", value) for name, value in policy["case_fractions"].items())
    criterion_table = table("CRITERIOS DE DISEÑO", [dict(Criterio=name, Expresion=value) for name, value in criteria],
                            (("Criterio", "Criterio"), ("Expresion", "Expresión o valor adoptado")))
    case_table = table("COMBINACIONES Y CÓDIGOS", [dict(Codigo=code, Nombre=name) for name, code in cases.items()],
                       (("Codigo", "Código"), ("Nombre", "Combinación original")))
    incidence = table("INCUMPLIMIENTOS Y DATOS PENDIENTES", issues(data),
                      (("Story", "Piso"), ("Unique_Name", "Col."), ("Paso", "Etapa"), ("Estado", "Estado"),
                       ("Motivo", "Explicación"), ("Cantidad", "N.º filas"), ("Referencias", "Referencias")),
                      "Se agrupan únicamente motivos idénticos por etapa, columna y piso; todas las ocurrencias figuran en el anexo.", True)
    introduction = introductory_tables(data)
    for section in [criterion_table, case_table, *introduction, *stages]:
        section.update(note="", empty_text="NO EVALUADO")
        if section.get("stage") == "resumen_pm":
            section["rows"] = [row for row in section["rows"] if row["Cantidad"]]
            section["columns"] = [("Estado", "Resultado"), ("Cantidad", "Columnas")]
    return dict(title=TITLE, paragraphs=paragraphs, introduction=introduction, cases=case_table, criteria=criterion_table,
                stages=stages, issues=incidence, details=control_details(data, governing), state=data.get("state"),
                input_hash=data.get("inputs_hash"), calculation_version=data.get("calculation_version"), autonomous=autonomous_body(data))


def annex_datasets(data):
    datasets = {f"resultados_{stage}": referenced(data, stage) for stage in data["tables"]}
    for name, value in data.get("inputs", {}).items():
        if isinstance(value, list) and all(isinstance(row, dict) for row in value):
            datasets[f"entrada_{name}"] = value
    contributions, hypotheses, checks = [], [], []
    for row in referenced(data, "bd"):
        for index, term in enumerate(row.get("Terms", []), 1):
            contributions.append(dict(term, Ref=f"{row['Ref']}.T{index}", Parent_Ref=row["Ref"],
                                      **{k: row.get(k) for k in ("Story", "Unique_Name", "Station", "Output_Case", "Step_Type")}))
    for row in referenced(data, "verificacion_pm"):
        for index, hypothesis in enumerate(row.get("Design_Cases", []), 1):
            reference = f"{row['Ref']}.H{index}"
            hypotheses.append(dict(hypothesis, Ref=reference, Parent_Ref=row["Ref"],
                                   **{k: row.get(k) for k in ("Story", "Unique_Name", "Station", "Load_Case", "Step_Type", "Metodo")}))
            for check in hypothesis.get("Fibers", {}).get("checks", []):
                checks.append(dict(check, Parent_Ref=reference))
    datasets.update(bd_contribuciones=contributions, pm_hipotesis=hypotheses, controles_precision=checks)
    points = []
    for name, values in data.get("inputs", {}).get("diagramas", {}).items():
        for index, point in enumerate(values, 1):
            points.append(dict(point, Diagrama=name, Punto=index))
    datasets["puntos_superficies"] = points
    datasets["incidencias"] = issues(data)
    types, mapping = property_groups(data)
    datasets.update(tipos_secciones=types, tipos_asignaciones=mapping)
    return datasets


def markdown_table(section):
    columns = section["columns"]
    header = "| " + " | ".join(label.replace("\n", " ") for _, label in columns) + " |"
    lines = [f"## {section['title']}", section.get("note", ""), ""]
    if not section["rows"]:
        return "\n".join([*lines, section.get("empty_text", "Sin resultados de evaluación.")])
    lines.extend([header, "| " + " | ".join("---" for _ in columns) + " |"])
    for row in section["rows"]:
        values = [display(row.get(field), field).replace("|", "\\|").replace("\n", " ") for field, _ in columns]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def render_compact_markdown(report, annex=None, images=None):
    if report.get("autonomous"):
        from axis.reportes.column_standalone_markdown import render_autonomous_markdown

        return render_autonomous_markdown(report, annex, images, markdown_table)
    parts = [f"# {report['title']}", *report["paragraphs"]]
    parts.extend(markdown_table(section) for section in [report["criteria"], report["cases"],
                                                        *report["introduction"], *report["stages"]])
    parts.append("## DESARROLLO DE CASOS CRÍTICOS")
    for detail in report["details"]:
        parts.append(f"### {detail['title']}\n\n{location_caption(detail)}")
        parts.append(markdown_table(table("Parámetros y resultados", parameter_rows(detail),
                                          (("Parametro", "Parámetro"), ("Valor", "Valor")))))
    if annex:
        parts.append("## ANEXOS DE CÁLCULO\n\n" + "\n".join(f"- [{name}]({path})" for name, path in annex["links"]))
    for name, path in images or []:
        from pathlib import Path

        parts.append(f"## Superficie de interacción – {name}\n\n![{name}]({Path(path).name})")
    return "\n\n".join(parts) + "\n"
