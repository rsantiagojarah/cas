"""Cortante, espesor, axial, acero, junta y agrietamiento en las tablas originales."""

from axis.reportes.plate_records import governing_webs, governing_cases, floor_number, control, mark, rounded as n, tf
from axis.reportes.plate_records import stage_control


def shear_tables(report, wall):
    rows = governing_webs(wall, "Vu_capacity_kg")
    report.original_section('5')
    report.original_table('5',
                 [[floor_number(wall, s), *[n(tf(w.get(k))) for k in ("Vu_capacity_kg", "Vc_kg", "Vs_adopted_kg", "Vn_kg", "phi_Vn_kg")],
                   mark(control(c, f"Alma {w['axis']}: corte amplificado")), mark(control(c, f"Alma {w['axis']}: límite Vn"))]
                  for s, i, c, w in rows])
    report.original_section('5A')
    report.original_table('5A',
                 [[floor_number(wall, s), f"{w['Acw_cm2']:,.0f}", n(w["fc_kg_cm2"], 0),
                   n(w.get("concrete", {}).get("height_cm"), 0), n(w["length_cm"], 0),
                   n(w.get("concrete", {}).get("ratio_h_l")), n(w.get("concrete", {}).get("alpha_c")),
                   n(tf(w.get("concrete", {}).get("Vc_initial_kg"))),
                   "1.00 (compresión)" if w.get("concrete", {}).get("tension_factor") == 1 else n(w.get("concrete", {}).get("tension_factor"), 4),
                   n(tf(w.get("Vc_kg")))] for s, i, c, w in rows])
    report.original_section('5B')
    report.original_table('5B',
                 [[floor_number(wall, s), f"{w['Acw_cm2']:,.0f}", n(w.get("rho_h_adopted"), 4),
                   n(w["fyt_kg_cm2"], 0), n(tf(w.get("Vs_adopted_kg")))] for s, i, c, w in rows])


def axial_tables(report, wall, sections):
    rows = governing_webs(wall, "Vu_capacity_kg")
    report.original_section('9A')
    report.original_table('9A',
                 [[floor_number(wall, s), n(w["height_cm"], 0), n(w.get("thickness", {}).get("height_over_25_cm"), 1),
                   n(w.get("thickness", {}).get("absolute_cm"), 0), n(w["thickness_cm"], 0),
                   mark(control(c, f"Alma {w['axis']}: espesor")), mark(control(c, f"Alma {w['axis']}: espesor")),
                   mark(control(c, f"Alma {w['axis']}: espesor"))] for s, i, c, w in rows])
    report.original_section('9B', {"14.5.2 ": ""})
    selected = governing_cases(wall, "axial", "p_min_tf", minimum=True)
    axial_rows = []
    for story, index, case in selected:
        axial = case.get("axial", {})
        empirical = axial.get("empirical", {})
        web = next(iter(case.get("webs", [])), {})
        area = sections.get(story["section"], {}).get("properties", {}).get("area_cm2", web.get("Acw_cm2"))
        capacity = empirical.get("capacity_tf") if empirical.get("applicable") else axial.get("compression_capacity_tf")
        axial_rows.append([floor_number(wall, story), n(-axial["p_min_tf"] if axial.get("p_min_tf") is not None else None),
                           f"{area:,.0f}" if area is not None else "-", empirical.get("k", "-"), n(story["height_cm"], 0),
                           n(web.get("thickness_cm"), 0), n(capacity), mark(control(case, "Dominio axial de diseño"))])
    report.original_table('9B', axial_rows)


def steel_joint_tables(report, wall):
    rows = governing_webs(wall, "rho_h_required")
    report.original_section('8C')
    report.paragraph("  (Criterio: Vua máximo por piso según TABLA 4 — no Vu capac. amplificado.)")
    report.original_table('8C',
                 [[floor_number(wall, s), n(tf(w.get("Vu_analysis_kg"))), n(tf(w.get("minimum_threshold_kg")), 1),
                   w.get("minimum_case"), *[n(w.get(k), 4) for k in ("rho_h_min", "rho_v_min", "rho_h_adopted", "rho_v_adopted")],
                   mark(control(c, f"Alma {w['axis']}: cuantía vertical distribuida"))] for s, i, c, w in rows])
    report.original_section('8D')
    report.paragraph("  (Nu = 0,9×Pcm desde los casos permanentes declarados, Location Bottom.)")
    report.paragraph("  (Vua TABLA 4 — φVn_junta ≥ Vua; φ=0,85 11.7.4.3.)")
    joint_rows = []
    for story, index, case, web in governing_webs(wall, "Vu_analysis_kg", location="Bottom"):
        joint = web.get("joint", {})
        contact = story.get("settings", {}).get("joint_contact", {})
        joint_rows.append([floor_number(wall, story), n(tf(joint.get("Vu_kg"))), n(tf(joint.get("phi_Vn_kg"))), joint.get("mu"),
                           n(contact.get("compression_tf")), n(tf(joint.get("compression_contact_kg"))), n(joint.get("Av_cm2")),
                           n(web.get("rho_v_adopted"), 4), mark(joint.get("state"))])
    report.original_table('8D', joint_rows)
    report.original_section('9')
    cracking_rows = []
    for story, index, case in governing_cases(wall, "cracking", "Mcr_tf_m"):
        detail = case.get("cracking", {})
        inertia = detail.get("inertia_cm4")
        cracking_rows.append([floor_number(wall, story), n(abs(detail["p_tf"]) if detail.get("p_tf") is not None else None),
                              f"{detail['area_cm2']:,.0f}" if detail.get("area_cm2") is not None else "-",
                              f"{inertia[0][0]:,.2f}" if inertia is not None else "-", "-", n(detail.get("Mcr_tf_m")),
                              n(detail.get("capacity_design_tf_m")), mark(stage_control(story, "Agrietamiento"))])
    report.original_table('9', cracking_rows, header_map={"Mn≥1.2*Mcr": "φMn≥Mcr"})
