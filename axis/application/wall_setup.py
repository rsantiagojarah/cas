"""Construcción y edición de configuraciones; contratos explícitos y campos existentes conservados."""

import copy
import re

from axis.data.plate_example import template
from axis.data.plate_config import positive, validate_config
from axis.data.cad_layers import selection_conflicts


def new_setup():
    config = template()
    config.update(title="Diseño de muros estructurales", output="results/muros", sections={}, walls=[])
    config["source"] = {"kind": "etabs", "joint_contact_cases": []}
    return config


def section_layers(name):
    suffix = re.sub(r"[^\w-]", "_", name)
    return {role: f"CAS_{prefix}_{suffix}" for role, prefix in
            (("concrete", "CONCRETE"), ("holes", "HOLES"), ("bars", "BARS"), ("web_bars", "WEB_BARS"))}


def new_section(name, materials, cad_path, units):
    section = copy.deepcopy(template()["sections"]["S1"])
    section.update(materials)
    section["cad"].update(path=cad_path, units=units, layers=section_layers(name))
    section["checks"] = {"webs": []}
    return section


def replace_walls(config, names, catalog, default_section):
    previous = {wall["pier"]: wall for wall in config["walls"]}
    walls = []
    for name in names:
        wall = copy.deepcopy(previous.get(name, {
            "pier": name,
            "axes": {"confirmed": False, "rotation_deg": 0, "d2_m": 0, "d3_m": 0},
            "checks": {"reinforcement_mode": "design", "boundary_method": "ESFUERZO", "joint_mu": 1},
        }))
        existing = {floor["name"]: floor for floor in wall.get("stories", [])}
        available = catalog["piers"][name]
        ordered = [story for story in catalog["order"] if story in available]
        wall["stories"] = [copy.deepcopy(existing.get(story, {"name": story, "section": default_section})) for story in ordered]
        for floor in wall["stories"]:
            floor.update(catalog["stories"][floor["name"]])
        walls.append(wall)
    config["walls"] = walls
    invalidate_manual_axes(config)


def invalidate_manual_axes(config, sections=None, *, walls=None, floors=None):
    """Una referencia manual confirmada requiere revisión cuando cambia su sección o catálogo."""
    for wall in config["walls"] if walls is None else walls:
        for floor in wall["stories"]:
            if sections is not None and floor["section"] not in sections:
                continue
            if floors is not None and floor["name"] not in floors:
                continue
            axes = floor.get("axes", wall.get("axes", {}))
            if axes.get("mode", "manual") == "manual" and axes.get("confirmed") is True:
                floor["axes"] = {**axes, "confirmed": False}


def apply_factors(config, walls, rx, ry, mu, x_combos, y_combos):
    positive(rx, "Rx")
    positive(ry, "Ry")
    positive(mu, "μ")
    if min(rx, ry) < 1 or set(x_combos) & set(y_combos):
        raise ValueError("R debe ser ≥1 y las combinaciones X/Y no deben superponerse.")
    if set(x_combos + y_combos) - set(config["combinations"]):
        raise ValueError("Combinación sísmica ajena a la configuración.")
    factors = {name: rx for name in x_combos}
    factors.update({name: ry for name in y_combos})
    for wall in walls:
        wall.setdefault("checks", {}).update(R=rx, R_by_combination=factors.copy(), joint_mu=mu,
                                             capacity_combinations=list(x_combos + y_combos),
                                             combination_directions={**dict.fromkeys(x_combos, "X"), **dict.fromkeys(y_combos, "Y")})


def validate_setup(config, base):
    validate_config(config)
    conflicts = selection_conflicts(config["sections"], base)
    if conflicts:
        raise ValueError("\n".join(dict.fromkeys(conflicts.values())))
    for section in config["sections"].values():
        for key, default in (("fc", None), ("fy", None), ("es", 2000000)):
            positive(section.get(key, default), key)
        for web in section.get("checks", {}).get("webs", []):
            positive(web.get("length_cm"), "Longitud efectiva")
            positive(web.get("thickness_cm"), "Espesor efectivo")
