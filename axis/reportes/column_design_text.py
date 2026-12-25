"""Presentación histórica de columnas a partir de resultados calculados y guardados."""
from axis.presentation.tables import format_table


LAYOUT = {
    "props": ("TABLA 1: PROPIEDADES DE COLUMNAS ANALIZADAS",
              ("Story", "Unique_Name", "k", "lu", "Ix", "Iy", "Ag", "Ec", "Bd", "fc", "fy")),
    "q": ("PASO 1: Indice de Estabilidad Q", ("Story", "Direction", "Pu", "Vus", "Drift_R", "Q", "Classification")),
    "esbeltez": ("PASO 2: Momentos Extremos (Esbeltez)",
                 ("Story", "Unique_Name", "M1_X", "M2_X", "M1_Y", "M2_Y", "Curvatura_X", "Curvatura_Y")),
    "segundo_orden": ("PASO 3: Efectos de Segundo Orden",
                      ("Story", "Unique_Name", "Direction", "Arriostrado", "k", "I", "r", "lu", "M1/M2",
                       "34-12(M1/M2)", "(k*lu)/r", "Ignorar_2do_Orden")),
    "cm": ("PASO 4: Factor Cm", ("Story", "Unique_Name", "M1_X", "M2_X", "Cm_X", "M1_Y", "M2_Y", "Cm_Y")),
    "bd": ("DESARROLLO DE Bd: CARGAS SOSTENIDAS POR COMBINACIÓN Y SECCIÓN",
           ("Story", "Unique_Name", "Station", "Output_Case", "Step_Type", "Pu_total_tf", "Pu_sost_tf", "Bd", "Bd_Source")),
    "delta": ("PASO 5: Factor de Amplificacion Delta",
              ("Story", "Unique_Name", "Pu", "EI_X", "Pc_X", "Cm_X", "Delta_X", "EI_Y", "Pc_Y", "Cm_Y", "Delta_Y")),
    "esfuerzos_finales": ("PASO 6: Esfuerzos Finales Amplificados",
                          ("Story", "Unique_Name", "Station", "Output_Case", "Step_Type", "P", "M2", "M3")),
    "momentos_nominales": ("PASO 7: Momentos Nominales",
                           ("Story", "Unique_Name", "Load_Case", "Step_Type", "Mn2_Inf", "Mn3_Inf", "Mn2_Sup", "Mn3_Sup")),
    "estados_sismicos": ("PASO 8: Estados Sismicos Combinados",
                         ("Story", "Unique_Name", "Load_Case", "Mn2_Inf", "Mn2_Sup", "Mn3_Inf", "Mn3_Sup")),
    "verificacion_pm": ("PASO 9: Verificacion P-M (Flexocompresion)",
                        ("Story", "Unique_Name", "Station", "Load_Case", "Step_Type", "Pu", "M2", "M3",
                         "Mu_Equiv", "Cap_Ultima", "Ratio", "Cumple")),
    "resumen_pm": ("RESUMEN: Verificacion P-M por Columna", ("Story", "Unique_Name", "Ratio_Max", "Cumple")),
}


def render_stage(data, stage):
    title, columns = LAYOUT[stage]
    rows = [dict(row, N=str(index)) for index, row in enumerate(data["tables"].get(stage, []), 1)]
    if stage == "props" and any(str(row.get(name) or "").strip() for row in rows for name in ("k2", "k3", "lu2", "lu3")):
        columns = ("Story", "Unique_Name", "k", "lu", "k2", "k3", "lu2", "lu3", "Ix", "Iy", "Ag", "Ec", "Bd", "fc", "fy")
    if stage == "props" and any(row.get("Bd_Mode") == "automatic" for row in rows):
        columns = (*columns, "Bd_Mode")
    if stage == "props" and any(row.get("h2") or row.get("h3") for row in rows):
        columns = (*columns, "h2", "h3", "Depth_Source")
    if stage in ("cm", "delta") and any("Output_Case" in row for row in rows):
        columns = (*columns[:2], "Output_Case", "Step_Type", *columns[2:])
        if stage == "delta":
            columns = (*columns[:2], "Station", *columns[2:], "Pu_sost_tf", "Bd", "Bd_Source", "Governing_Step")
    if stage == "esfuerzos_finales" and any(row.get("M2_Min_tf_m") or row.get("M3_Min_tf_m") for row in rows):
        columns = (*columns, "M2_Min_tf_m", "M3_Min_tf_m")
    if any(row.get("Estado") in ("SIN VERIFICAR", "NO CUMPLE") for row in rows):
        columns = (*columns, "Estado", "Motivo")
    note = ""
    if stage == "delta":
        note = "\n  δns=Cm/[1-Pu/(0.75Pc)] ≥1; Pu/Pc en kgf. X corresponde a M3; Y a M2.\n"
        if any(str(row.get("Step_Type", "")).upper() in ("MAX", "MIN") for row in rows):
            note += "  Max/Min: la mayor compresión de la misma estación/combinación gobierna la cota de magnificación.\n"
    elif stage == "estados_sismicos":
        note = "\n  Capacidades Mn informativas; no sustituyen las solicitaciones de ETABS.\n"
    elif stage == "segundo_orden":
        note = "\n  E.060 10.11.5: klu/r ≤100 para elementos a compresión; excederlo es NO CUMPLE.\n"
    elif stage == "esfuerzos_finales":
        note = "\n  E.060 10.12.3.2: Mmín=Pu(0.015+0.03h), h en m, antes de δ; mínimos tabulados ya magnificados.\n"
        note += "  Se conserva el signo; cero se verifica en ambos sentidos. Max/Min aplica mínimos a sus hipótesis P-M.\n"
    elif stage == "resumen_pm":
        ok = sum(row.get("Cumple") == "Si" for row in rows)
        failed = sum(row.get("Cumple") == "No" for row in rows)
        note = f"\n  {ok}/{len(rows)} columnas cumplen; {failed} no cumplen; {len(rows)-ok-failed} sin verificar.\n"
    elif stage == "bd":
        policy = data.get("inputs", {}).get("bd", {}).get("policy", {})
        note = "\n  Axiales en tf; compresión positiva. Se conserva la suma original firmada en el desglose.\n"
        if policy.get("live_fraction") is not None:
            note += f"  Fracción viva sostenida declarada: {policy['live_fraction']}.\n"
    text = title + note + "\n\n" + format_table(rows, columns=["N", *columns])
    if stage == "bd":
        components = []
        for row in rows:
            for term in row.get("Terms", []):
                components.append({name: row.get(name) for name in ("Story", "Unique_Name", "Station", "Output_Case", "Step_Type")}
                                  | term)
        if components:
            fields = ("Story", "Unique_Name", "Station", "Output_Case", "Step_Type", "case", "combination_factor",
                      "sustained_fraction", "P_case_tf", "P_sost_tf")
            text += "\n\nDESGLOSE DE CONTRIBUCIONES SOSTENIDAS\n\n" + format_table(components, columns=fields)
    return text


def render_design(data):
    scope = "todas las estaciones importadas" if data["scope"] == "all" else "parcial: Station 0"
    parts = ["PROCEDIMIENTO DE DISEÑO DE COLUMNAS E.060\nAlcance: " + scope]
    parts.extend(render_stage(data, stage) for stage in LAYOUT if stage in data["tables"])
    if data["tables"].get("cortante"):
        from axis.reportes.column_shear_text import render_shear_text

        parts.append(render_shear_text(data))
    return "\n\n".join(parts)
