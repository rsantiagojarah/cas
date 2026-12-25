"""Tablas 1 a 4 con los encabezados y orden del reporte original."""

from axis.reportes.plate_records import cases, web_cases, rounded as n, tf, metres, control, mark
from axis.reportes.wall_text import locations


def demand_tables(report, wall, sections):
    records = cases(wall, descending=True)
    groups = locations(records)
    report.original_section('1')
    for location in groups:
        if len(groups) > 1:
            report.paragraph(f"  Location={location}")
        report.original_table('1',
                     [[s["name"], wall["pier"], c["raw_force"]["Output Case"],
                       *[n(c["raw_force"][key]) for key in ("P", "V2", "M3", "V3", "M2", "T")]]
                      for s, i, c in records if c["raw_force"].get("Location") == location])
    report.original_section('2')
    for name in dict.fromkeys(s["section"] for s in wall["stories"]):
        section = sections.get(name, {})
        report.paragraph(f"  Diagrama asignado: nominal={name} ({len(section.get('nominal', []))} pts), "
                         f"último={name} ({len(section.get('ultimate', []))} pts). Origen: CAD por fibras.")
    for location in groups:
        if len(groups) > 1:
            report.paragraph(f"  Location={location}")
        rows = []
        for story, index, case in records:
            raw = case["raw_force"]
            if raw.get("Location") != location:
                continue
            demand = next((x.get("demand") for x in case["checks"] if x["name"] == "Interacción PMM"), None)
            vector = case.get("design_force", case.get("force", raw))
            rows.append([story["name"], raw["Output Case"], n(vector["P"]), n(vector["M2"]), n(vector["M3"]), n(demand),
                         n(case.get("capacity_design", {}).get("moment_tf_m")), n(case.get("radial_ratio")), mark(control(case, "Interacción PMM"))])
        report.original_table('2', rows)


def base_tables(report, wall):
    records = wall.get("boundary_global", {}).get("base_combinations", [])
    base = wall["stories"][0] if wall["stories"] else {}
    originals = {i: c for s, i, c in cases(wall) if s["name"] == base.get("name")}
    report.original_section('3', {"(SX)": "(SX/SY)"})
    rows = []
    for row in records:
        case = originals.get(row["case_id"], {})
        rows.append([base.get("name"), row["combination"], n(case.get("raw_force", {}).get("P")), n(row["Vua_tf"]),
                     n(row["Mua_tf_m"]), n(metres(row["ratio_height_cm"])), n(metres(row["length_cm"])),
                     n(metres(row["two_stories_cm"])), n(metres(row["required_extent_cm"]))])
    report.original_table('3', rows)


def capacity_tables(report, wall):
    report.original_section('4')
    rows = web_cases(wall, descending=True)
    keys = list(dict.fromkeys((w["axis"], c["raw_force"]["Location"]) for s, i, c, w in rows))
    for axis, location in keys:
        selected = []
        for story, index, case, web in rows:
            if web["axis"] != axis or case["raw_force"].get("Location") != location:
                continue
            combinations = story.get("settings", {}).get("capacity_combinations")
            if combinations is not None and case["raw_force"]["Output Case"] not in combinations:
                continue
            mn, mua = web.get("Mn_tf_m"), web.get("Mua_tf_m")
            vector = web.get("design_force", case["raw_force"])
            ratio = mn / mua if mn is not None and mua else None
            selected.append([story["name"], case["raw_force"]["Output Case"], n(vector["P"]),
                             n(tf(web.get("Vu_analysis_kg"))), n(mua), n(mn), n(ratio), web.get("R"),
                             n(web.get("factor_capacity_unrestricted", web.get("factor_capacity"))), n(tf(web.get("Vu_capacity_kg")))])
        if selected:
            if len(keys) > 1:
                report.paragraph(f"  Dirección local {axis}; Location={location}")
            report.original_table('4', selected)
