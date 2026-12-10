"""Asignaciones por grupos y referencia explícita de ejes, sin deducirla del nombre del pier."""

from axis.application.wall_setup import invalidate_manual_axes, replace_walls


def target_walls(prompt, config):
    names = [wall["pier"] for wall in config["walls"]]
    selected = prompt.select("Muros a modificar", names, names)
    return [wall for wall in config["walls"] if wall["pier"] in selected]


def choose_walls(prompt, config, catalog):
    defaults = [wall["pier"] for wall in config["walls"]] or list(catalog["piers"])
    selected = prompt.select("Muros a diseñar", catalog["piers"], defaults)
    replace_walls(config, selected, catalog, next(iter(config["sections"])))


def assign_types(prompt, config):
    walls = target_walls(prompt, config)
    available = list(dict.fromkeys(floor["name"] for wall in walls for floor in wall["stories"]))
    selected = prompt.select("Pisos a modificar", available, available)
    names = list(config["sections"])
    options = {str(i): name for i, name in enumerate(names, 1)}
    section = options[prompt.choice("Tipo para los pisos seleccionados", options)]
    for wall in walls:
        for floor in wall["stories"]:
            if floor["name"] in selected:
                if floor["section"] != section:
                    invalidate_manual_axes(config, walls=[wall], floors={floor["name"]})
                floor["section"] = section


def edit_axes(prompt, config):
    walls = target_walls(prompt, config)
    options = {"1": "Pendiente de comprobar", "2": "Giro y origen manuales",
               "3": "Referencia de Section Designer asignada en ETABS", "4": "CAD en coordenadas globales reales"}
    mode = prompt.choice("Correspondencia CAD–ETABS", options)
    if mode == "1":
        axes = {"confirmed": False, "rotation_deg": 0, "d2_m": 0, "d3_m": 0}
    elif mode == "2":
        previous = walls[0].get("axes", {})
        prompt.write("Desplazamientos: centroide de sección menos origen ETABS, en ejes locales ETABS 2/3.")
        axes = {
            "mode": "manual",
            "rotation_deg": prompt.number("Giro de correspondencia (grados)", previous.get("rotation_deg", 0)),
            "d2_m": prompt.number("Desplazamiento d2 (m)", previous.get("d2_m", 0)),
            "d3_m": prompt.number("Desplazamiento d3 (m)", previous.get("d3_m", 0)),
        }
        axes["confirmed"] = prompt.yes("He comprobado el giro y ambos orígenes para los muros seleccionados")
    elif mode == "3":
        axes = {"mode": "section_designer", "section_name": prompt.required("Nombre exacto de la sección SD")}
    else:
        if not prompt.yes("El dibujo conserva las coordenadas globales reales del modelo"):
            prompt.write("No se cambió la referencia de ejes.")
            return
        axes = {"mode": "global_cad"}
    floors = list(dict.fromkeys(floor["name"] for wall in walls for floor in wall["stories"]))
    selected = prompt.select("Pisos donde aplicar esta referencia", floors, floors)
    for wall in walls:
        if all(floor["name"] in selected for floor in wall["stories"]):
            wall["axes"] = axes.copy()
            for floor in wall["stories"]:
                floor.pop("axes", None)
        else:
            for floor in wall["stories"]:
                if floor["name"] in selected:
                    floor["axes"] = axes.copy()


def show_summary(prompt, config):
    prompt.write(f"\n{config.get('title', 'Muros estructurales')} — configuración preparada:")
    prompt.write("Combinaciones: " + ", ".join(config["combinations"]))
    for name, section in config["sections"].items():
        prompt.write(f"  Tipo {name}: f'c={section['fc']:g}, fy={section['fy']:g}; {section['cad']['path']} ({section['cad']['units']})")
    for wall in config["walls"]:
        prompt.write("  " + wall["pier"] + ": " + ", ".join(f"{f['name']}→{f['section']}" for f in wall["stories"]))
        checks = wall.get("checks", {})
        prompt.write(f"    R={checks.get('R', 'pendiente')}; R por combinación={checks.get('R_by_combination', {})}; μ={checks.get('joint_mu', 1)}")
        axes = [floor.get("axes", wall.get("axes", {})) for floor in wall["stories"]]
        pending = any(a.get("mode", "manual") == "manual" and a.get("confirmed") is not True for a in axes)
        prompt.write("    Ejes: pendientes; no se podrá verificar todavía." if pending else
                     "    Ejes: referencia declarada; se comprobará al ejecutar el flujo.")
