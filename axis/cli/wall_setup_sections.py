"""Edición guiada de materiales y tipos CAD, sin dibujar ni interpretar cotas del plano."""

import copy

from axis.application.wall_setup import invalidate_manual_axes, new_section


def materials(prompt, defaults=None):
    defaults = defaults or {}
    return {
        "fc": prompt.number("f'c (kgf/cm²)", defaults.get("fc", 210), positive=True),
        "fy": prompt.number("fy (kgf/cm²)", defaults.get("fy", 4200), positive=True),
        "es": prompt.number("Es (kgf/cm²)", defaults.get("es", 2000000), positive=True),
    }


def edit_materials(prompt, config):
    selected = prompt.select("Tipos a modificar", config["sections"], list(config["sections"]))
    values = materials(prompt, config["sections"][selected[0]])
    for name in selected:
        config["sections"][name].update(values)


def configure_type(prompt, config, name, common, path, units, dimensions=None):
    previous = config["sections"].get(name)
    previous_cad = copy.deepcopy(previous["cad"]) if previous is not None else None
    section = previous if previous is not None else new_section(name, common, path, units)
    prompt.write(f"\nTipo {name}: un corte CAD por armado diferente, reutilizable en varios pisos y muros.")
    cad = section["cad"]
    cad["path"] = prompt.required("Archivo CAD", cad.get("path", path)).strip('"')
    cad["units"] = prompt.choice("Unidades CAD", {"mm": "milímetros", "cm": "centímetros", "m": "metros"}, cad.get("units", units))
    cad["rotation_deg"] = prompt.number("Giro propio del dibujo CAD (grados)", cad.get("rotation_deg", 0))
    prompt.write("Capas: " + ", ".join(f"{role}={layer}" for role, layer in cad["layers"].items()))
    if prompt.yes("Personalizar nombres de capas"):
        for role, layer in cad["layers"].items():
            cad["layers"][role] = prompt.required(f"Capa {role}", layer)
    checks = section.setdefault("checks", {})
    previous_webs = {str(web["axis"]): web for web in checks.get("webs", [])}
    selected = prompt.select("Direcciones de alma efectiva", ["2", "3"], list(previous_webs) or ["2"])
    webs = []
    for axis in selected:
        web = dict(previous_webs.get(axis, {}))
        suggestion = dimensions if axis == "2" and dimensions else [None, None]
        prompt.write(f"Alma local {axis}: confirme las dimensiones efectivas para corte y predimensionamiento.")
        web.update(
            axis=int(axis),
            length_cm=prompt.number("Longitud efectiva (cm)", web.get("length_cm", suggestion[0]), positive=True),
            thickness_cm=prompt.number("Espesor efectivo (cm)", web.get("thickness_cm", suggestion[1]), positive=True),
            preliminary_bar_diameter_mm=prompt.number("Diámetro preliminar de núcleo (mm)",
                                                      web.get("preliminary_bar_diameter_mm", 16), positive=True),
        )
        webs.append(web)
    checks["webs"] = webs
    config["sections"][name] = section
    if previous_cad is not None and previous_cad != cad:
        invalidate_manual_axes(config, {name})


def initial_types(prompt, config, common, catalog):
    path = prompt.required("Archivo CAD común (puede dibujarlo después)", "muros.dxf").strip('"')
    units = prompt.choice("Unidades del dibujo", {"mm": "milímetros", "cm": "centímetros", "m": "metros"}, "cm")
    names = prompt.names("Tipos de sección separados por comas", "S1")
    dimensions = next((floor.get("dimensions_cm") for floors in catalog["piers"].values()
                       for floor in floors.values() if floor.get("dimensions_cm")), None)
    for name in names:
        configure_type(prompt, config, name, common, path, units, dimensions)


def edit_types(prompt, config):
    names = list(config["sections"])
    options = {str(i): name for i, name in enumerate(names, 1)}
    options["+"] = "Añadir un tipo"
    selected = prompt.choice("Tipo a editar", options)
    if selected == "+":
        while True:
            name = prompt.required("Identificador del nuevo tipo")
            if name not in config["sections"]:
                break
            prompt.write("Ese tipo ya existe; elija otro identificador.")
        common = materials(prompt, config["sections"][names[0]])
        reference = config["sections"][names[0]]
    else:
        name = options[selected]
        reference = config["sections"][name]
        common = {key: reference.get(key, default) for key, default in (("fc", 210), ("fy", 4200), ("es", 2000000))}
    configure_type(prompt, config, name, common, reference["cad"]["path"], reference["cad"]["units"])
