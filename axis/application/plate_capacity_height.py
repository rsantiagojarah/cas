"""Altura crítica del procedimiento original, con fuerzas en los ejes de la sección."""

from axis.application.plate_axes import resolve_axes
from axis.application.plate_inputs import settings_for, transform_force
from axis.muros.amplification import critical_height


def capacity_heights(config, wall, floors, frame, sections, source):
    base = floors[0]
    settings = settings_for(config, wall, base, floors, source)
    bundle = sections[base["section"]]
    axes = base.get("axes", wall.get("axes", {}))
    rows = frame[frame["Story"].astype(str) == base["name"]].to_dict("records")
    combinations = settings.get("capacity_combinations")
    transformed = []
    for row in rows:
        if row["Location"] != "Bottom" or (combinations is not None and row["Output Case"] not in combinations):
            continue
        reference = resolve_axes(axes, config, wall, base, row, bundle, source)
        transformed.append(transform_force(row, reference))
    physical = [dict(piso=i, Story=f["name"], hm=f["height_cm"]) for i, f in enumerate(floors, 1)]
    result = {}
    for web in settings.get("webs", []):
        axis = int(web["axis"])
        forces = [{**row, "V2": row[f"V{axis}"], "M3": row["M3" if axis == 2 else "M2"]} for row in transformed]
        result[axis] = critical_height(forces, physical, float(web["length_cm"])) * 100
    return result
