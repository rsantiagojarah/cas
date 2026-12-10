"""Reporte multipiso con el formato original de muros y resultados persistidos."""

from pathlib import Path
from axis.reportes.wall_docx import create_wall_docx
from axis.reportes.wall_text import WallText
from axis.reportes.plate_figures import figures
from axis.reportes.plate_ascii_loads import demand_tables, base_tables, capacity_tables
from axis.reportes.plate_ascii_design import shear_tables, axial_tables, steel_joint_tables
from axis.reportes.plate_ascii_boundaries import boundary_tables
from axis.reportes.plate_ascii_annex import preliminary
from axis.reportes.plate_records import rounded as n
from axis.reportes.wall_text_docx import fit_ascii_grids

TITLE = "REPORTE DE DISEÑO MULTIPISO DE MUROS (RNE E.060)"


def compact_combinations(combinations):
    original = {"1.4CM+1.7CV", "1.25(CM+CV)+SX", "1.25(CM+CV)+SY", "0.9CM+SX", "0.9CM+SY"}
    if len(combinations) == 5 and {name.replace(" ", "").upper() for name in combinations} == original:
        return "1.4CM+1.7CV / 1.25(CM+CV)+SX/SY / 0.9CM+SX/SY"
    return " / ".join(combinations)


def number(value):
    return f"{value:g}" if isinstance(value, (int, float)) else str(value)


def wall_header(report, wall, data):
    stories = wall["stories"]
    settings = stories[0].get("settings", {}) if stories else {}
    contacts = [s for s in stories if s.get("settings", {}).get("joint_contact", {}).get("known")]
    locations = list(dict.fromkeys(c["raw_force"]["Location"] for s in stories for c in s.get("cases", []) if not c.get("reference_only")))
    report.lines.append(f"Importado desde {data['source']['kind'].upper()}: Pier '{wall['pier']}', {len(stories)} pisos")
    report.lines.append(f"Filtros: Location={'+'.join(locations).lower()}, Combos={compact_combinations(data['config']['combinations'])}")
    contact_cases = data["config"].get("source", {}).get("joint_contact_cases", [])
    if contact_cases:
        factor = number(settings.get("joint_contact_factor", 0.9)).replace(".", ",")
        report.lines.append(f"Juntas (TABLA 8D): Nu={factor}×Pcm desde Pier Forces casos {'+'.join(contact_cases)}, "
                            f"Bottom ({len(contacts)}/{len(stories)} pisos).")
    else:
        report.lines.append(f"Juntas (TABLA 8D): Nu de contacto declarado ({len(contacts)}/{len(stories)} pisos).")
    report.section(f"DISENO MULTIPISO: {wall['pier']}   ->   {wall['state']}")
    names = list(dict.fromkeys(s["section"] for s in stories))
    for name in names:
        section = data.get("sections", {}).get(name, {})
        definition = section.get("definition", data["config"].get("sections", {}).get(name, {}))
        webs = next((s.get("settings", {}).get("webs", []) for s in stories if s["section"] == name), [])
        for web in webs:
            tag = f" ({name}, alma {web['axis']})" if len(names) > 1 or len(webs) > 1 else ""
            report.lines.append(f"  Geometria{tag}: lm={web['length_cm']:g} cm  "
                                f"t={web['thickness_cm']:g} cm  Acw={web['length_cm'] * web['thickness_cm']:g} cm2")
        tag = f" ({name})" if len(names) > 1 else ""
        report.lines.append(f"  Materiales{tag}: f'c={number(n(definition.get('fc')))}  fy={number(n(definition.get('fy')))}  "
                            f"fyt={number(n(settings.get('fyt', definition.get('fy'))))} kg/cm2")
    height = wall.get("boundary_global", {}).get("total_height_cm")
    if height is not None:
        report.lines.append(f"  H_total={height:g} cm  ({height / 100:.2f} m)")
    factors = settings.get("R_by_combination", settings.get("R", "-"))
    if isinstance(factors, dict):
        report.lines.append("  Factor R (ductilidad E.030), por combinación:")
        report.lines.extend(f"    {name}: {value:g}" for name, value in factors.items())
    else:
        report.lines.append(f"  Factor R (ductilidad E.030): {factors}")


def create_plate_report(data, output):
    """Mantiene el contrato público y el generador Word histórico, sin recalcular."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    parts, texts = [f"# {TITLE}"], [TITLE]
    if data["stage"] == "verify":
        for wall in data["walls"]:
            report = WallText()
            wall_header(report, wall, data)
            demand_tables(report, wall, data.get("sections", {}))
            base_tables(report, wall)
            capacity_tables(report, wall)
            shear_tables(report, wall)
            boundary_tables(report, wall)
            axial_tables(report, wall, data.get("sections", {}))
            steel_joint_tables(report, wall)
            body = report.text()
            parts.append(f"## Muro {wall['pier']}\n```text\n{body}\n```")
            texts.append(f"Muro {wall['pier']}\n{body}")
    else:
        report = WallText()
        preliminary(report, data)
        parts.append(f"## Predimensionamiento\n```text\n{report.text()}\n```")
        texts.append(report.text())
    (output / "reporte_placas.md").write_text("\n\n".join(parts) + "\n", encoding="utf-8")
    (output / "reporte_placas.txt").write_text("\n\n".join(texts) + "\n", encoding="utf-8")
    plots = figures(data, output) if data["stage"] == "verify" else {}
    images = [(name, str(paths[1])) for name, paths in plots.items()]
    path = output / "reporte_placas.docx"
    if not create_wall_docx(parts, str(path), images):
        raise RuntimeError("No se pudo generar el reporte Word de muros.")
    fit_ascii_grids(path)
    return path
