"""Correspondencia de placas/pisos y transformación explícita de fuerzas simultáneas."""

import math
from axis.data.plate_config import check_axes, positive
from axis.muros.coordinates import transform_demand
from axis.muros.plate_contacts import contact_normal


def physical_stories(wall, source_meta):
    floors = []
    for original in wall["stories"]:
        floor = dict(original)
        actual = source_meta.get("stories", {}).get(floor["name"])
        if source_meta.get("kind") == "etabs" and actual is None:
            raise ValueError(f"Story no encontrado en ETABS: {floor['name']}")
        if actual:
            for key in ("height_cm", "elevation_cm"):
                if key in floor and abs(float(floor[key]) - actual[key]) > 0.01:
                    raise ValueError(f"Altura/elevación configurada contradice ETABS: {floor['name']}")
                floor[key] = actual[key]
        positive(floor.get("height_cm"), "height_cm")
        elevation = floor.get("elevation_cm")
        if not isinstance(elevation, (float, int)) or not math.isfinite(elevation):
            raise ValueError("Declare elevaciones físicas; no se ordenan los pisos por sus nombres.")
        floors.append(floor)
    if len({f["elevation_cm"] for f in floors}) != len(floors):
        raise ValueError("Pisos con elevaciones duplicadas.")
    return sorted(floors, key=lambda f: f["elevation_cm"])


def settings_for(config, wall, floor, floors, source_meta=None):
    section = config["sections"][floor["section"]]
    settings = {**section.get("checks", {}), **wall.get("checks", {}), **floor.get("checks", {})}
    settings.update(
        height_cm=floor["height_cm"],
        total_height_cm=sum(f["height_cm"] for f in floors),
        remaining_height_cm=sum(f["height_cm"] for f in floors if f["elevation_cm"] >= floor["elevation_cm"]),
    )
    locations = settings.get("design_locations", ["Bottom"] if settings.get("reinforcement_mode") == "design" else ["Top", "Bottom"])
    if not isinstance(locations, list) or not locations or len(set(locations)) != len(locations) or set(locations) - {"Top", "Bottom"}:
        raise ValueError("design_locations debe ser una lista no vacía de Top/Bottom, sin duplicados.")
    settings["design_locations"] = list(locations)
    if "joint_normal_kg" not in settings and config.get("source", {}).get("joint_contact_cases"):
        source = source_meta or {}
        contact = contact_normal(source.get("contact_records", []), wall["pier"], floor["name"],
                                 config["source"]["joint_contact_cases"], float(settings.get("joint_contact_factor", 0.9)))
        settings.update(joint_normal_kg=contact["normal_kg"], joint_contact_source=contact["source"], joint_contact=contact)
    return settings


def transform_force(force, axes, *, require_confirmation=True):
    transform = check_axes(axes, require_confirmation=require_confirmation)
    p, m2, m3 = transform_demand(float(force["P"]), float(force["M2"]), float(force["M3"]), **transform)
    angle = math.radians(transform["rotation_deg"])
    c, s = math.cos(angle), math.sin(angle)
    v2, v3 = float(force["V2"]), float(force["V3"])
    torsion = float(force["T"]) - transform["d2_m"] * v3 + transform["d3_m"] * v2
    return {**force, "P": p, "M2": m2, "M3": m3, "V2": c * v2 + s * v3, "V3": -s * v2 + c * v3, "T": torsion}
