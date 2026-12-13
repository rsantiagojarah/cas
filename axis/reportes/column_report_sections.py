"""Los nueve pasos históricos, resumidos con filas íntegras y criterios explícitos."""
from collections import Counter
from axis.reportes.column_design_text import LAYOUT
from axis.reportes.column_report_records import finite, matched_stage, pm_governing, referenced, worst_rows
from axis.reportes.column_report_summary import property_groups, verification_matrix, issues, control_details
from axis.reportes.column_portrait_layout import portrait_panels


COMMON = (("Story", "Piso"), ("Unique_Name", "Col."))
TRACE = (("Caso", "Comb."), ("Station", "Est.\n[m]"), ("Step_Type", "Paso"))
REFERENCE = ()


def table(title, rows, columns, note="", landscape=False):
    visible = [(field, label) for field, label in columns if field not in ("Ref", "Referencias", "Parent_Ref")]
    return dict(title=title, rows=rows, columns=visible, note=note, landscape=False)


def maximum(field):
    return lambda row: finite(row.get(field))


def step_sections(data, cases):
    governing = pm_governing(data)
    selections = {"q": referenced(data, "q"), "esbeltez": referenced(data, "esbeltez"),
                  "segundo_orden": referenced(data, "segundo_orden"),
                  "cm": worst_rows(referenced(data, "cm"), [maximum("Cm_X"), maximum("Cm_Y")]),
                  "bd": worst_rows(referenced(data, "bd"), [maximum("Bd")]),
                  "delta": worst_rows(referenced(data, "delta"), [maximum("Delta_X"), maximum("Delta_Y")]),
                  "verificacion_pm": governing, "resumen_pm": referenced(data, "resumen_pm")}
    for stage in ("esfuerzos_finales", "momentos_nominales", "estados_sismicos"):
        selections[stage] = matched_stage(data, stage, governing)
    columns = {
        "q": (("Story", "Piso"), ("Direction", "Eje global"), ("Pu", "ΣPu\n[tf]"), ("Vus", "Vus\n[tf]"),
              ("Drift_R", "Δ/h"), ("Q", "Q"), ("Classification", "Clasificación"), *REFERENCE),
        "esbeltez": (*COMMON, ("M1_X", "M1 X\n[tf·m]"), ("M2_X", "M2 X\n[tf·m]"),
                     ("M1_Y", "M1 Y\n[tf·m]"), ("M2_Y", "M2 Y\n[tf·m]"), *REFERENCE),
        "segundo_orden": (*COMMON, ("Direction", "Flexión"), ("k", "k"), ("lu", "lu\n[cm]"), ("r", "r\n[cm]"),
                          ("(k*lu)/r", "klu/r"), ("34-12(M1/M2)", "Límite\nesbeltez"),
                          ("Ignorar_2do_Orden", "Ignorar\n2.º orden"), ("Estado", "Estado"), *REFERENCE),
        "cm": (*COMMON, (("Caso", "Comb.")), ("Step_Type", "Paso"), ("M1_X", "M1 X\n[tf·m]"),
               ("M2_X", "M2 X\n[tf·m]"), ("Cm_X", "Cm X"), ("M1_Y", "M1 Y\n[tf·m]"),
               ("M2_Y", "M2 Y\n[tf·m]"), ("Cm_Y", "Cm Y"), *REFERENCE),
        "bd": (*COMMON, *TRACE, ("Pu_total_tf", "Pu total\n[tf]"), ("Pu_sost_tf", "Pu sost.\n[tf]"), ("Bd", "Bd"), *REFERENCE),
        "delta": (*COMMON, *TRACE, ("Bd", "Bd"), ("Delta_X", "δ X"), ("Delta_Y", "δ Y"), *REFERENCE),
        "esfuerzos_finales": (*COMMON, *TRACE, ("P", "P\n[tf]"), ("M2", "M2\n[tf·m]"), ("M3", "M3\n[tf·m]"),
                              ("M2_Min_tf_m", "M2 mín.\n[tf·m]"), ("M3_Min_tf_m", "M3 mín.\n[tf·m]"), *REFERENCE),
        "momentos_nominales": (*COMMON, ("Caso", "Comb."), ("Step_Type", "Paso"),
                               *((f"Mn{axis}_{end}", f"Mn{axis} {end}\n[tf·m]") for axis in (2, 3) for end in ("Inf", "Sup")),
                               *REFERENCE),
        "estados_sismicos": (*COMMON, ("Caso", "Comb."),
                             *((f"Mn{axis}_{end}", f"Mn{axis} {end}\n[tf·m]") for axis in (2, 3) for end in ("Inf", "Sup")),
                             *REFERENCE),
        "verificacion_pm": (*COMMON, *TRACE, ("Pu", "Pu\n[tf]"), ("M2", "M2\n[tf·m]"), ("M3", "M3\n[tf·m]"),
                            ("Cap_Ultima", "Cap. M a Pu\n[tf·m]"), ("Ratio", "Ratio PMM"), ("Cumple", "Cumple"), *REFERENCE),
        "resumen_pm": (*COMMON, ("Ratio_Max", "Ratio máx."), ("Estado", "Estado"), *REFERENCE),
    }
    notes = {
        "q": "Se muestran todos los pisos y direcciones. Q≤0.06 permite clasificar el entrepiso como arriostrado.",
        "esbeltez": "Momentos extremos guardados. X corresponde a M3; Y a M2. Unidades de momento: tf·m.",
        "segundo_orden": "r=√(I/Ag). Se conserva el control por eje: klu/r≤100 en compresión; "
                         "el límite mostrado determina si se puede ignorar el segundo orden.",
        "cm": "Cm=0.6+0.4(M1/M2)≥0.4. Se selecciona el Cm máximo por eje y columna, conservando cada fila completa.",
        "bd": "Bd=Pu_sostenida/Pu_total, sumando contribuciones firmadas. "
              "Máximo Bd por columna como resumen informativo; no sustituye el Bd propio de cada demanda. "
              "El desglose íntegro está en bd_contribuciones.csv.",
        "delta": "Máximos δ por eje y columna, cada uno con su combinación y estación. "
                 "EI=0.4EcIg/(1+Bd); Pc=π²EI/(klu)²; δ=Cm/[1−Pu/(0.75Pc)]≥1. Pu y Pc se calculan en kgf.",
        "esfuerzos_finales": "Fila amplificada del caso que gobierna P-M. Mmín=Pu(0.015+0.03h), h en m, antes de δ. "
                              "Para Max/Min, la hipótesis P-M gobernante se muestra en PASO 9; no es una fila simultánea de ETABS.",
        "momentos_nominales": "Capacidades informativas del caso gobernante P-M; no son solicitaciones de ETABS.",
        "estados_sismicos": "Estados de capacidad del caso gobernante P-M. Se mantienen las filas originales seleccionadas.",
        "verificacion_pm": "Una hipótesis gobernante por columna. Pu, M2 y M3 pertenecen a la misma combinación, "
                           "estación e hipótesis; se conservan sus signos y su referencia de superficie. "
                           "Ratio PMM: intersección radial 3D guardada; no equivale necesariamente a Mu/Cap. M a Pu.",
        "resumen_pm": "Dictámenes guardados: no se vuelven a calcular a partir de valores redondeados.",
    }
    result = []
    for stage in LAYOUT:
        if stage == "props" or stage not in data["tables"]:
            continue
        rows = []
        for original in selections[stage]:
            name = original.get("Output_Case", original.get("Load_Case", ""))
            step = str(original.get("Step_Type", ""))
            number = str(original.get("Step_Number", ""))
            rows.append(dict(original, Caso=cases.get(name, name), Step_Type=(step + " " + number).strip()))
        visible_columns = columns[stage]
        if stage == "resumen_pm":
            counts = Counter(row.get("Estado", "SIN VERIFICAR") for row in rows)
            rows = [dict(Estado=state, Cantidad=counts[state]) for state in ("CUMPLE", "NO CUMPLE", "SIN VERIFICAR")]
            visible_columns = (("Estado", "Dictamen guardado"), ("Cantidad", "Columnas"))
        section = table(LAYOUT[stage][0], rows, visible_columns, notes[stage], len(visible_columns) >= 10)
        section.update(stage=stage, total=len(data["tables"].get(stage, [])))
        result.extend(portrait_panels(section))
    return result, governing


def introductory_tables(data):
    types, mapping = property_groups(data)
    matrix = verification_matrix(data, mapping)
    tables = [table("MATRIZ GENERAL DE VERIFICACIONES", matrix,
                    (*COMMON, ("Tipo", "Tipo"), ("Q", "Q global X/Y"), ("Esbeltez", "Esbeltez"),
                     ("Magnificacion", "Magnificación"), ("Ratio_Max", "Ratio PMM"), ("Estado", "Dictamen"), *REFERENCE),
                    "VERIFICADO indica que la etapa pudo completarse. El dictamen final es el guardado por el cálculo.", True),
              table(LAYOUT["props"][0], types,
                    (("Tipo", "Tipo"), ("Seccion", "Sección"), ("Cantidad", "N.º"), ("h2", "h2\n[cm]"),
                     ("h3", "h3\n[cm]"), ("Ag", "Ag\n[cm²]"), ("fc", "f’c\n[kgf/cm²]"),
                     ("fy", "fy\n[kgf/cm²]"), ("Ec", "Ec\n[kgf/cm²]"), ("Ix", "I22\n[cm⁴]"), ("Iy", "I33\n[cm⁴]")),
                    "Tipos agrupados solo cuando sección, dimensiones, área, inercias y materiales coinciden exactamente.", True),
              ]
    tables[0]["stage"], tables[1]["stage"] = "matrix", "props"
    return [panel for section in tables for panel in portrait_panels(section)]
