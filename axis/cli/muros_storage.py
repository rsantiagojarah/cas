"""Persistencia de un diseño ETABS ya evaluado, con identidad de las fuerzas fuente."""

from pathlib import Path
from axis.core.database import read_csv, write_csv, write_results_csv, read_json, write_json


def safe_name(value):
    return "".join(c for c in value if c.isalnum() or c in "-_") or "muro"


def store_design(project, definition, floors, result, frame):
    name = result["nombre"]
    definitions = [r for r in read_csv(project, "muros_def") if r.get("nombre") != name]
    definitions.append(definition)
    write_csv(project, definitions, "muros_def", ["nombre", "lm", "t", "fc", "fy", "fyt"])
    all_floors = [r for r in read_csv(project, "muros_pisos") if r.get("muro") != name] + floors
    fields = ["muro", "piso", "Story", "hm", "Pu", "Vu", "Mu", "Mn_manual", "c", "Combinacion", "Location"]
    write_csv(project, [{k: r.get(k, "") for k in fields} for r in all_floors], "muros_pisos", fields)
    folder = Path(project) / "results" / "muros_multi"
    folder.mkdir(parents=True, exist_ok=True)
    stem = safe_name(name)
    for floor in result["pisos"]:
        write_results_csv(project, f"muros_multi/{stem}_P{floor['piso']}.csv", [floor])
    records = frame.to_dict("records")
    fields = ["Story", "Output Case", "Location", "Step Type", "Step Number", "P", "V2", "V3", "T", "M2", "M3"]
    originals = [{k: row.get(k, "") for k in fields} for row in records]
    write_results_csv(project, f"muros_multi/{stem}_etabs.csv", originals, fields)
    write_results_csv(project, f"muros_multi/{stem}_combinaciones.csv", originals, fields)
    saved = read_json(project, "muros_verificaciones.json") or {}
    saved[name] = result
    write_json(project, "muros_verificaciones.json", saved)


def store_report(project, name, report, result=None):
    from axis.reportes.wall_docx import create_wall_docx as _generar_docx_muros

    folder = Path(project) / "results"
    folder.mkdir(parents=True, exist_ok=True)
    base = f"muros_multi_reporte_{safe_name(name)}"
    contents = [f"# Diseño de muro {name}\n\n```text\n{report}\n```"]
    images = []
    if result is not None and result.get("pm_resultados"):
        from axis.cli.pm_plotter import save_superficie_interaccion

        assignments = read_csv(project, "muro_asignaciones")
        assignment = next((a for a in assignments if a.get("muro") == name), {})
        section = assignment.get("Diagrama_Ultimo") or assignment.get("Diagrama_Nominal")
        diagrams = read_json(project, "diagramas.json") or {}
        points = diagrams.get(f"{section}_ultimo")
        if points:
            path = folder / f"muro_multi_{safe_name(name)}_pm.png"
            demands = [
                {"P": row["P_diagrama"], "M2": row["M2_diagrama"], "M3": row["M3_diagrama"]}
                for row in result["pm_resultados"]
                if "P_diagrama" in row
            ]
            save_superficie_interaccion(points, str(path), subtitulo=name, puntos_esfuerzo=demands)
            images.append((name, str(path)))
            contents.append(f"\n![Interacción {name}]({path.name})\n")
    (folder / f"{base}.md").write_text("\n".join(contents), encoding="utf-8")
    generated = _generar_docx_muros(contents, str(folder / f"{base}.docx"), images)
    return f"Reporte: results/{base}.md" + (f" y {base}.docx" if generated else "")
