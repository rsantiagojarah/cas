"""Distribuye tablas anchas en paneles verticales con las mismas claves y filas fuente."""
from axis.reportes.column_report_records import finite, worst_rows, display


KEYS = ("Story", "Unique_Name")
CASE = (*KEYS, "Caso", "Station", "Step_Type")
PANELS = {
    "props": [(" — Geometría", ("Tipo", "Seccion", "Cantidad", "h2", "h3", "Ag")),
              (" — Materiales e inercias", ("Tipo", "fc", "fy", "Ec", "Ix", "Iy"))],
    "segundo_orden": [(" — Parámetros", (*KEYS, "Direction", "k", "lu", "r", "(k*lu)/r")),
                       (" — Verificación", (*KEYS, "Direction", "(k*lu)/r", "34-12(M1/M2)", "Ignorar_2do_Orden", "Estado"))],
    "cm": [(" — Flexión X (M3)", (*KEYS, "Caso", "Step_Type", "M1_X", "M2_X", "Cm_X")),
           (" — Flexión Y (M2)", (*KEYS, "Caso", "Step_Type", "M1_Y", "M2_Y", "Cm_Y"))],
    "esfuerzos_finales": [(" — Momentos amplificados", (*CASE, "P", "M2", "M3")),
                          (" — Momentos mínimos", (*CASE, "P", "M2_Min_tf_m", "M3_Min_tf_m"))],
    "verificacion_pm": [(" — Solicitaciones gobernantes", (*CASE, "Pu", "M2", "M3")),
                        (" — Capacidad y cumplimiento", (*CASE, "Cap_Ultima", "Ratio", "Cumple"))],
}


def portrait_panels(section):
    stage = section.get("stage")
    columns = [(field, label) for field, label in section["columns"] if field not in ("Ref", "Referencias", "Parent_Ref")]
    section = dict(section, columns=columns, landscape=False)
    if stage == "matrix":
        section["rows"] = [dict(row, Q=display(row.get("Q_X"), "Q") + "\n" + display(row.get("Q_Y"), "Q"))
                           for row in section["rows"]]
    profiles = PANELS.get(stage)
    if profiles is None:
        return [section]
    panels = []
    labels = dict(columns)
    for index, (suffix, fields) in enumerate(profiles):
        rows = section["rows"]
        if stage == "cm":
            metric = "Cm_X" if index == 0 else "Cm_Y"
            rows = worst_rows(rows, [lambda row: finite(row.get(metric))])
        panel = dict(section, title=section["title"] + suffix, rows=rows,
                     columns=[(field, labels[field]) for field in fields if field in labels])
        if index:
            panel["note"] = ("Se mantienen los mismos tipos de sección." if stage == "props" else
                             "Cada fila conserva su piso, columna, eje o combinación y estación; "
                             "los resultados completos permanecen en los anexos.")
        panels.append(panel)
    return panels
