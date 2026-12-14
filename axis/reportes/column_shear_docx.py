"""Desarrollo formal y ecuaciones editables de los casos transversales gobernantes."""
from axis.reportes.bridge_report_style import reference_equation
from axis.reportes.column_formula_legends import add_formula_legend
from axis.reportes.column_report_audit import number_text as n
from axis.reportes.column_report_sections import table
from axis.reportes.native_tables import add_native_table


def equation(doc, expression, definitions):
    reference_equation(doc.add_paragraph(), expression)
    add_formula_legend(doc, expression, definitions=definitions, reference_style=True)


def add_shear_docx(doc, content):
    if content is None:
        return
    doc.add_heading("6 Diseño y verificación por cortante", level=1)
    systems = content["systems"]
    doc.add_paragraph(f"Sistema global X: {systems['X']}; sistema global Y: {systems['Y']}. "
                      "Los cortantes se presentan en ejes locales ETABS: V2–M3 y V3–M2.")
    for index, row in enumerate(content["cases"], 1):
        doc.add_heading(f"6.{index} Caso gobernante — {row['Section']}", level=2)
        doc.add_paragraph(f"{row['Story']}, columna {row['Unique_Name']}; V{row['Axis']}; "
                          f"{'extremos' if row['Zone'] == 'End' else 'zona central'}. {row['Demand_Basis']}.")
        doc.add_paragraph("Operación: " + ("diseño de separaciones." if row["Mode"] == "design" else "verificación del armado adoptado."))
        geom = row["Geometry"]
        width, depth = geom[f"h{5-row['Axis']}"], geom[f"d{row['Axis']}"]
        parameters = [("Altura libre entre caras [cm]", geom["clear_height_cm"]),
                      ("bw / d [cm]", f"{n(width)} / {n(depth)}"),
                      ("P para Vc [tf]", row["Pu_Vc"]), ("Caso / estación de P", f"{row['Vc_Case']} / {n(row['Vc_Station'])} m"),
                      ("Vu de análisis [tf]", row["Vu_Analysis"]),
                      ("Caso / estación de V", f"{row['Analysis_Case']} {row['Analysis_Step']} / {n(row['Analysis_Station'])} m"),
                      ("V por capacidad [tf]", row.get("Vcap")), ("V con sismo ×2,5 [tf]", row.get("V25")),
                      ("Vu de diseño [tf]", row["Vu_Design"]), ("fyt utilizado [kgf/cm²]", row["fyt_Used"]),
                      ("f'c [kgf/cm²]", row["fc_kg_cm2"]), ("Vc / Vs requerido / Vs máximo [tf]",
                       f"{n(row['Vc'])} / {n(row['Vs_Required'])} / {n(row['Vs_Max'])}"),
                      ("Av/s mínimo / por cortante [cm²/cm]", f"{n(row['Av_s_Min'])} / {n(row['Av_s_Shear'])}"),
                      ("Av/s requerido [cm²/cm]", row["Av_s_Final"]), ("Av/s adoptado [cm²/cm]", row["Av_s_Adopted"]),
                      ("Separación adoptada / límite [cm]", f"{n(row['Spacing_cm'])} / {n(row['S_Applicable_Limit'])}"),
                      ("Lo adoptada / mínima [cm]", f"{n(row['Lo_cm'])} / {n(row['Lo_Required'])}")]
        states = row.get("Capacity_States", [])
        if states:
            factor = "1.25·" if row["Rule"] == "21.6" else ""
            equation(doc, f"V_{{cap}}={factor}(M_{{n,+}}+M_{{n,-}})/h_{{libre}}+V_{{g}}",
                     [("V_{cap}", "cortante por capacidad [tf]"), ("M_{n,+}", "máxima resistencia nominal positiva [tf·m]"),
                      ("M_{n,-}", "magnitud máxima de la resistencia nominal negativa [tf·m]"),
                      ("h_{libre}", "distancia libre entre caras de nudos [m]"),
                      ("V_g", "magnitud del cortante isostático gravitatorio transversal adoptado [tf]")])
            for sign, state in zip(("+", "−"), states):
                parameters.append((f"Mn{sign} / P correspondiente [tf·m / tf]", f"{n(state['moment'])} / {n(state['p'])}"))
            parameters.append(("Cortante isostático gravitatorio [tf]", row["Gravity_Isostatic"]))
        if row["Vc"] > 0:
            equation(doc, "V_c=0.17·√f'c·(1+N_u/(14·A_g))·b_w·d/9806.65",
                     [("V_c", "resistencia nominal del concreto [tf]"), ("f’_c", "resistencia del concreto [MPa]"),
                      ("N_u", "compresión axial positiva [N]"), ("A_g", "área bruta [mm²]"),
                      ("b_w", "ancho resistente [mm]"), ("d", "peralte efectivo [mm]")])
            reference_equation(doc.add_paragraph(),
                               f"V_c=0.17·{n(row['Root_fc_MPa'])}·{n(row['Concrete_Factor'])}·"
                               f"{n(row['Bw_mm'])}·{n(row['Depth_mm'])}/9806.65={n(row['Vc'])} tf")
        else:
            equation(doc, "V_c=0", [("V_c", "resistencia nominal del concreto adoptada [tf]")])
        add_native_table(doc, dict(table("Parámetros y resultados guardados", [dict(Magnitud=k, Valor=v) for k, v in parameters],
                                        (("Magnitud", "Magnitud"), ("Valor", "Valor"))), heading_level=3, widths=[2.1, 1]))
        if row["Detail_Rule"] == "21.6":
            equation(doc, "A_{sh}/s=max[0.3·(A_g/A_{ch}−1),0.09]·b_c·f'c/f_{yt}",
                     [("A_{sh}/s", "área de confinamiento por separación [cm²/cm]"), ("A_g", "área bruta [cm²]"),
                      ("A_{ch}", "área al exterior de estribos [cm²]"), ("b_c", "ancho del núcleo normal a las ramas [cm]"),
                      ("f’_c", "resistencia del concreto [kgf/cm²]"), ("f_{yt}", "fluencia transversal [kgf/cm²]")])
            doc.add_paragraph(f"Ash/s mínimo: {n(row['Ash_s_Required'])} cm²/cm; "
                              f"bc={n(row['Core_Width_cm'])} cm; Ach={n(geom['Ach'])} cm²; hx={n(row['Hx_cm'])} cm.")
        equation(doc, "φ·(V_c+V_s)≥V_u; V_s=A_v·f_{yt}·d/(1000·s)",
                 [("φ", "factor de reducción de resistencia, 0,85 [adimensional]"),
                  ("V_c", "resistencia nominal del concreto [tf]"), ("V_s", "resistencia nominal del acero [tf]"),
                  ("V_u", "cortante de diseño [tf]"), ("A_v", "suma de áreas de ramas resistentes por dirección [cm²]"),
                  ("f_{yt}", "fluencia transversal [kgf/cm²]"),
                  ("d", "peralte efectivo adoptado [cm]"), ("s", "separación de estribos [cm]")])
        reference_equation(doc.add_paragraph(), f"φV_n={n(row['Phi_Vn'])} tf; V_u={n(row['Vu_Design'])} tf")
        doc.add_paragraph(f"Resultado: {row['Estado']}. Referencias: E.060 {row['Rule']}, "
                          "9.3.2.3, 11.3, 11.5 y 11.6.1.")
    for section in content["tables"]:
        add_native_table(doc, dict(section, heading_level=2))
