"""Recalcular datos guardados y publicar el mismo resultado en CSV, consola y Word."""

from pathlib import Path
import pandas as pd
from axis.core.database import read_csv, read_json, write_json, read_results_csv, write_results_csv
from axis.core.exceptions import InvalidInput
from axis.engine.engine import run
from axis.cli.muros_etabs import parse_options
from axis.cli.muros_verification import evaluate_from_project
from axis.cli.muros_report import render_multi
from axis.cli.muros_storage import safe_name, store_report


def saved_design(arguments, report=False):
    from axis.cli import muros_etabs

    if not arguments:
        raise InvalidInput("Indique el nombre del muro.")
    project, name = muros_etabs.services().project(), arguments[0]
    definition = next((d for d in read_csv(project, "muros_def") if d.get("nombre") == name), None)
    floors = [f for f in read_csv(project, "muros_pisos") if f.get("muro") == name]
    if not definition or not floors:
        raise InvalidInput(f"Faltan definición o pisos de {name}.")
    options = parse_options(arguments[1:])
    inputs = []
    for floor in floors:
        item = {key: float(floor[key]) * scale for key, scale in (("hm", 1), ("Pu", 1000), ("Vu", 1000), ("Mu", 100000))}
        item["piso"] = int(floor["piso"])
        for key, scale in (("Mn_manual", 100000), ("c", 1)):
            if floor.get(key) not in (None, "", "None"):
                item[key] = float(floor[key]) * scale
        inputs.append(item)
    result = run("diseno", "muro_multi", {**definition, **options, "pisos": inputs})
    result.update(joint_Av=options["joint_Av"], joint_mu=1.0, n_sotanos=options.get("n_sotanos", 0))
    forces = read_results_csv(project, f"muros_multi/{safe_name(name)}_etabs.csv")
    if forces:
        frame = pd.DataFrame(forces)
        for key in ("P", "V2", "V3", "T", "M2", "M3"):
            frame[key] = pd.to_numeric(frame[key], errors="raise")
        result = evaluate_from_project(result, floors, definition, project, frame)
    folder = Path(project) / "results" / "muros_multi"
    folder.mkdir(parents=True, exist_ok=True)
    for story in result["pisos"]:
        write_results_csv(project, f"muros_multi/{safe_name(name)}_P{story['piso']}.csv", [story])
    stored = read_json(project, "muros_verificaciones.json") or {}
    stored[name] = result
    write_json(project, "muros_verificaciones.json", stored)
    text = render_multi(result, floors, definition)
    return text + ("\n\n" + store_report(project, name, text, result) if report else "")


def all_reports(arguments):
    from axis.cli import muros_etabs
    from axis.reportes.wall_docx import create_wall_docx as _generar_docx_muros

    project = muros_etabs.services().project()
    definitions = read_csv(project, "muros_def")
    selected = [d for d in definitions if arguments and d["nombre"] == arguments[0]]
    if arguments and not selected:
        raise InvalidInput(f"Muro no definido: {arguments[0]}")
    selected = selected or definitions
    outputs = [saved_design([d["nombre"], *arguments[1:]] if arguments else [d["nombre"]], report=True) for d in selected]
    contents = [f"```text\n{text}\n```" for text in outputs]
    folder = Path(project) / "results"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "muros_multi_reporte_general.md").write_text("\n\n".join(contents), encoding="utf-8")
    _generar_docx_muros(contents, str(folder / "muros_multi_reporte_general.docx"), [])
    return "\n\n".join(outputs)
