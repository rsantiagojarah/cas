"""Contenido único de cada desarrollo, compartido por Word y Markdown."""
from axis.reportes.column_report_audit import number_text
from axis.reportes.column_report_parameters import location_caption
from axis.reportes.column_report_sections import table


def case_content(item):
    content = []

    def paragraph(text):
        content.append(dict(kind="paragraph", text=text))

    def section(title, rows, columns):
        value = table(title, rows, columns)
        value.update(kind="table", heading_level=3, empty_text="NO REGISTRADO")
        content.append(value)

    source, delta, assignment, n = item["source"], item["delta"], item["assignment"], number_text
    paragraph(location_caption(dict(Source=source, Story=source["Story"], Unique_Name=source["Unique_Name"])))
    paragraph(f"Referencia ETABS → CAD: giro={n(assignment.get('Giro'))}°; "
              f"d2={n(assignment.get('Origen2'))} m; d3={n(assignment.get('Origen3'))} m.")
    paragraph("M2c=M2−P·d3; M3c=M3+P·d2. M2CAD=cosθ·M2c+sinθ·M3c; M3CAD=−sinθ·M2c+cosθ·M3c.")
    section("Solicitaciones originales de ETABS", item["raw"],
            (("Step_Type", "Paso"), ("P", "P [tf]"), ("M2", "M2 [tf·m]"), ("M3", "M3 [tf·m]")))
    section("Parámetros de magnificación", [delta],
            (("Pu", "Pu [kgf]"), ("Bd", "βd"), ("Cm_X", "Cm X"), ("Delta_X", "δ X"), ("Cm_Y", "Cm Y"), ("Delta_Y", "δ Y")))
    if item["bd"]:
        paragraph(f"Cargas sostenidas para magnificación: extremo {delta.get('Governing_Step') or 'simultáneo'}; "
                  f"Pu={n(delta.get('Pu'))} kgf.")
        section("Contribuciones de carga sostenida", item["bd"].get("Terms", []),
                (("case", "Caso"), ("combination_factor", "Factor"), ("sustained_fraction", "Fracción sostenida"),
                 ("P_case_tf", "P caso [tf]"), ("P_sost_tf", "P sostenida [tf]")))
    section("Parámetros y resultados — sustituciones numéricas", item["equations"],
            (("Operacion", "Comprobación"), ("Sustitucion", "Sustitución y resultado")))
    paragraph("Mmín se aplica antes de δ cuando corresponde considerar esbeltez. "
              "En Max/Min, los vértices de diseño incorporan los mínimos con el Pu de cada hipótesis.")
    section("Momentos amplificados en ejes ETABS", item["final"],
            (("Step_Type", "Paso"), ("P", "P [tf]"), ("M2", "M2 [tf·m]"), ("M3", "M3 [tf·m]"),
             ("M2_Min_tf_m", "Mmín,2·δ [tf·m]"), ("M3_Min_tf_m", "Mmín,3·δ [tf·m]")))
    section("Hipótesis gobernante en ejes CAD", [source],
            (("Pu", "Pu [tf]"), ("M2", "M2 [tf·m]"), ("M3", "M3 [tf·m]"), ("Ratio", "η radial"), ("Estado", "Resultado")))
    method = "Envolvente biaxial Max/Min" if str(source.get("Metodo", "")).startswith("cota rectangular") else source.get("Metodo", "")
    paragraph(f"Procedimiento P–M2–M3: {method}.")
    radial = item["radial"]
    if radial:
        paragraph(f"η={n(source.get('Ratio'))}; t=1/η={n(radial['t'])}. Intersección radial: "
                  f"(Pu/η, M2/η, M3/η)=({n(radial['P_radial'])} tf, {n(radial['M2_radial'])} tf·m, "
                  f"{n(radial['M3_radial'])} tf·m). Criterio: η≤1.")
    fibers = source.get("Fibers", {})
    if fibers.get("c_nominal_cm") is not None:
        section("Estado nominal a Pu constante", [fibers],
                (("c_nominal_cm", "c nominal [cm]"), ("normal_nominal_deg", "Normal del eje neutro [°]"),
                 ("nominal_capacity_tf_m", "Mn [tf·m]")))
    precision = source.get("Fibers", {}).get("checks", [])
    section("Precisión de la consulta gobernante",
            [dict(row, demand=n(row.get("demand")), capacity=n(row.get("capacity")),
                  Resultado="VERIFICADO" if row.get("ok") else "SIN VERIFICAR") for row in precision],
            (("name", "Control"), ("demand", "Error relativo estimado"), ("capacity", "Tolerancia"), ("Resultado", "Resultado")))
    if source.get("Motivo"):
        section("Resultado del control", [source], (("Estado", "Resultado"), ("Motivo", "Condición de evaluación")))
    return content
