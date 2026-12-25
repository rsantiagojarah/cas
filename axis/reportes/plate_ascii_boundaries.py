"""Elementos de borde con las tablas 6, 7 y 8 del reporte original."""

from axis.reportes.plate_records import cases, governing_cases, floor_number, rounded as n, metres


def boundary_tables(report, wall):
    report.original_section('6')
    rows = governing_cases(wall, "boundary", "sigma_compression_kg_cm2")
    methods = {c.get("boundary", {}).get("method") for s, i, c in rows}
    if "DEFORMACION" in methods:
        report.original_table('6',
                     [[floor_number(wall, s), c["raw_force"]["Output Case"], n(c["raw_force"]["P"]), "-",
                       n(metres(c.get("boundary", {}).get("c_nominal_cm"))), n(metres(s.get("settings", {}).get("delta_u_cm"))),
                       n(metres(c.get("boundary", {}).get("limit"))),
                       requirement(c.get("boundary", {}).get("requires"))]
                      for s, i, c in rows])
    else:
        report.table(["Piso", "σ\n(kg/cm²)", "0.20\nf'c", "0.15\nf'c", "Estado"],
                     [[floor_number(wall, s), n(c.get("boundary", {}).get("sigma_compression_kg_cm2")),
                       n(c.get("boundary", {}).get("stress_on_kg_cm2")), n(c.get("boundary", {}).get("stress_off_kg_cm2")),
                       requirement(c.get("boundary", {}).get("requires"), "ON", "OFF")]
                      for s, i, c in rows])
    report.original_section('7')
    selected = max(rows, key=lambda row: row[2].get("boundary", {}).get("c_nominal_cm") or 0) if rows else None
    if selected:
        story, index, case = selected
        boundary = case.get("boundary", {})
        width = boundary.get("section_depth_cm", next(iter(case.get("webs", [])), {}).get("length_cm"))
        report.original_table('7',
                     [[n(metres(width)), n(metres(boundary.get("c_nominal_cm"))), n(metres(boundary.get("length_c_minus_depth_cm"))),
                       n(metres(boundary.get("length_c_half_cm"))),
                       n(metres(boundary.get("required_length_cm")))]])
    requires = [c.get("boundary", {}).get("requires") for s, i, c in rows]
    result = "SI" if any(value is True for value in requires) else "NO" if requires and all(value is False for value in requires) else "SV"
    report.paragraph(f"  Requiere elemento de borde: {result}")
    report.original_section('8')
    base = wall["stories"][0] if wall["stories"] else {}
    original = {i: c for s, i, c in cases(wall) if s["name"] == base.get("name")}
    report.original_table('8',
                 [[base.get("name"), r["combination"], n(original.get(r["case_id"], {}).get("raw_force", {}).get("P")),
                   n(r["Vua_tf"]), n(r["Mua_tf_m"]), n(metres(r["ratio_height_cm"])), n(metres(r["length_cm"])),
                   n(metres(r["two_stories_cm"])), n(metres(r["required_extent_cm"]))]
                  for r in wall.get("boundary_global", {}).get("base_combinations", [])])


def requirement(value, yes="SI", no="NO"):
    return yes if value is True else no if value is False else "SV"
