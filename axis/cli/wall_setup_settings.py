"""Selección de combinaciones y factores por dirección global, ingresados por el usuario."""

from axis.application.wall_setup import apply_factors
from axis.cli.wall_setup_assignments import target_walls


def configure_factors(prompt, config, walls=None):
    walls = walls if walls is not None else target_walls(prompt, config)
    existing = walls[0].get("checks", {})
    factors = existing.get("R_by_combination", {})
    directions = existing.get("combination_directions", {})
    old_rx = existing.get("R", 6)
    old_ry = next((factors[key] for key, direction in directions.items() if direction == "Y" and key in factors),
                  next((value for value in factors.values() if value != old_rx), old_rx))
    rx = prompt.number("Rx", old_rx, minimum=1)
    ry = prompt.number("Ry", old_ry, minimum=1)
    mu = prompt.number("Coeficiente de fricción μ", existing.get("joint_mu", 1), positive=True)
    combinations = config["combinations"]
    # Las etiquetas solo proponen una selección que el usuario confirma; nunca definen ejes del pier.
    x_defaults = [name for name in combinations if name in factors and factors[name] == old_rx]
    y_defaults = [name for name in combinations if name in factors and factors[name] == old_ry and old_ry != old_rx]
    if directions:
        x_defaults = [name for name in combinations if directions.get(name) == "X"]
        y_defaults = [name for name in combinations if directions.get(name) == "Y"]
    elif not factors:
        x_defaults = [name for name in combinations if "SX" in name.upper()]
        y_defaults = [name for name in combinations if "SY" in name.upper()]
    prompt.write("Seleccione las combinaciones sísmicas X e Y. Las restantes no tendrán amplificación por capacidad.")
    x = prompt.select("Combinaciones que usan Rx", combinations, x_defaults, empty=True)
    y = prompt.select("Combinaciones que usan Ry", combinations, y_defaults, empty=True)
    while set(x) & set(y):
        prompt.write("Una combinación no puede pertenecer a ambas direcciones; vuelva a seleccionar Y.")
        y = prompt.select("Combinaciones que usan Ry", combinations, [v for v in y if v not in x], empty=True)
    apply_factors(config, walls, rx, ry, mu, x, y)


def select_combinations(prompt, config, catalog):
    available = catalog.get("combinations", [])
    if available:
        defaults = [name for name in config.get("combinations", []) if name in available] or available
        config["combinations"] = prompt.select("Combinaciones de diseño", available, defaults)
    else:
        config["combinations"] = prompt.names("Nombres exactos de combinaciones", ",".join(config.get("combinations", [])))
    cases = catalog.get("cases", [])
    if config["source"].get("kind") == "etabs":
        defaults = config["source"].get("joint_contact_cases", []) or [name for name in ("Dead", "CM") if name in cases]
        if cases:
            selected = prompt.select("Casos permanentes para compresión de junta", cases, defaults, empty=True)
        else:
            value = prompt.text("Casos permanentes separados por comas (ninguno = contacto cero)", ",".join(defaults) or "ninguno")
            selected = [] if value.casefold() == "ninguno" else [v.strip() for v in value.split(",") if v.strip()]
        config["source"]["joint_contact_cases"] = selected


def manual_catalog(prompt):
    names = prompt.names("Nombres exactos de piers ETABS")
    floors = prompt.names("Pisos en orden de abajo hacia arriba, separados por comas")
    height = prompt.number("Altura común de piso (cm)", positive=True)
    elevation = prompt.number("Elevación de la base (cm)", 0)
    stories = {}
    for floor in floors:
        actual = prompt.number(f"Altura de {floor} (cm)", height, positive=True)
        elevation += actual
        stories[floor] = {"height_cm": actual, "elevation_cm": elevation}
    return {"piers": {name: {floor: {} for floor in floors} for name in names}, "stories": stories,
            "order": floors, "combinations": [], "cases": []}


def configured_catalog(config):
    stories, piers = {}, {}
    for wall in config["walls"]:
        piers[wall["pier"]] = {}
        for floor in wall["stories"]:
            name = floor["name"]
            stories[name] = {key: floor[key] for key in ("height_cm", "elevation_cm") if key in floor}
            piers[wall["pier"]][name] = {}
    return {"stories": stories, "piers": piers, "order": list(stories), "combinations": list(config["combinations"]),
            "cases": list(config["source"].get("joint_contact_cases", []))}
