"""Orquestación de importación/diseño; nunca ejecuta análisis ni cambia el modelo."""

from axis.core.exceptions import InvalidInput
from axis.engine.engine import run
from axis.application.wall_verification import evaluate_from_project
from axis.cli.muros_report import render_multi
from axis.cli.muros_storage import store_design, store_report


def parse_options(arguments):
    options = {"boundary_method": None, "delta_u": None, "joint_Av": None, "R": 6.0}
    positionals = []
    index = 0
    while index < len(arguments):
        token = arguments[index].upper()
        if token in ("DEFORMACION", "ESFUERZO"):
            options["boundary_method"] = token
        elif token == "SOTANO":
            index += 1
            if index >= len(arguments):
                raise InvalidInput("SOTANO requiere el número de pisos.")
            options["n_sotanos"] = int(arguments[index])
        else:
            try:
                positionals.append(float(arguments[index]))
            except ValueError as exc:
                raise InvalidInput(f"Parámetro desconocido: {arguments[index]}") from exc
        index += 1
    if len(positionals) > 3:
        raise InvalidInput("Use [delta_u] [joint_Av] [R].")
    options.update(zip(("delta_u", "joint_Av", "R"), positionals))
    return options


from axis.application.wall_services import default_wall_sources

services = default_wall_sources


def design_from_etabs(arguments):
    import pandas as pd
    from axis.data.wall_stories import reference_floors

    source = services()
    if len(arguments) < 7:
        raise InvalidInput("Uso: muro etabs-diseno nombre lm t fc fy fyt pier [método] [delta_u] [joint_Av] [R]")
    name, pier = arguments[0], arguments[6]
    try:
        lm, thickness, fc, fy, fyt = map(float, arguments[1:6])
    except ValueError as exc:
        raise InvalidInput("Geometría y materiales deben ser numéricos.") from exc
    project = source.project()
    options = parse_options(arguments[7:])
    source.reset()
    records, _ = source.forces(pier)
    frame = pd.DataFrame(records)
    heights, elevations = source.stories()
    floors = reference_floors(frame, name, heights, elevations)
    names = [f["Story"] for f in floors]
    joints = source.contacts(pier, names)
    inputs = []
    for floor in floors:
        number = int(floor["piso"])
        data = dict(piso=number, hm=floor["hm"], Pu=floor["Pu"] * 1000, Vu=floor["Vu"] * 1000, Mu=floor["Mu"] * 100000)
        if number in joints:
            data["Pcm_junta_tn"], data["Nu_junta_kg"] = joints[number]
        inputs.append(data)
    definition = dict(nombre=name, lm=lm, t=thickness, fc=fc, fy=fy, fyt=fyt)
    result = run("diseno", "muro_multi", {**definition, **options, "pisos": inputs})
    result.update(joint_Av=options["joint_Av"], joint_mu=1.0, n_sotanos=options.get("n_sotanos", 0))
    result = evaluate_from_project(result, floors, definition, project, frame)
    store_design(project, definition, floors, result, frame)
    report = render_multi(result, floors, definition)
    return report + "\n\n" + store_report(project, name, report, result)
