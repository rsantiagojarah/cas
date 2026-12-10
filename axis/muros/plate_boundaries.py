"""Extensión vertical del confinamiento: demanda gobernante y continuidad entre pisos."""

import math
from axis.muros.plate_webs import check, status
from axis.muros.boundaries import stress_boundary_required


def stress_continuity(stories):
    previous = False
    for story in stories:
        if story.get("settings", {}).get("reinforcement_mode") != "design":
            continue
        cases = [c for c in story.get("cases", []) if c.get("boundary", {}).get("method") == "ESFUERZO"]
        if not cases:
            continue
        maximum = max(cases, key=lambda c: c["boundary"]["sigma_compression_kg_cm2"])["boundary"]
        active = stress_boundary_required(maximum["sigma_compression_kg_cm2"], maximum["stress_on_kg_cm2"],
                                          maximum["stress_off_kg_cm2"], previous)
        for case in cases:
            detail = case["boundary"]
            if active and not detail.get("requires") and detail["sigma_compression_kg_cm2"] >= detail["stress_off_kg_cm2"]:
                detail["requires"] = True
                length = detail.get("required_length_cm")
                detail["designed_length_cm"] = length
                case["checks"].append(check("Longitud de borde por continuidad", True if length is not None else None,
                                            length, length, "cm", "Continuidad en la banda 0.15..0.20 f'c del procedimiento original."))
                case["state"] = status(case["checks"])
        previous = active


def base_extents(stories, total_height, two_stories):
    records = []
    for index, case in enumerate(stories[0].get("cases", []), 1):
        force = case.get("force")
        if not force or force["Location"] != "Bottom":
            continue
        settings = stories[0].get("settings", {})
        combinations = settings.get("capacity_combinations")
        if combinations is not None and force["Output Case"] not in combinations:
            continue
        for web in settings.get("webs", []):
            axis = int(web["axis"])
            moment = abs(force["M3" if axis == 2 else "M2"])
            shear = abs(force[f"V{axis}"])
            bounds = case.get("scalar_bounds")
            ratio = (moment / (4 * shear) * 100 if shear > 0 else (total_height if moment else 0)) if bounds is None else None
            extent = min(total_height, max(float(web["length_cm"]), ratio, two_stories)) if ratio is not None else None
            records.append(dict(case_id=index, combination=force["Output Case"], step=force.get("Step Type"), axis=axis,
                                Mua_tf_m=moment, Vua_tf=shear, ratio_height_cm=ratio, length_cm=web["length_cm"],
                                two_stories_cm=two_stories, required_extent_cm=extent,
                                note="Requiere demandas correlacionadas." if bounds else "Demanda simultánea de la base."))
    return records


def global_boundaries(wall):
    stories = wall["stories"]
    if not stories:
        return
    stress_continuity(stories)
    total_height = sum(story["height_cm"] for story in stories)
    two_stories = sum(story["height_cm"] for story in stories[:2])
    base_extent = 0.0
    for case in stories[0].get("cases", []):
        detail = case.get("boundary", {})
        if detail.get("method") == "DEFORMACION" and detail.get("requires"):
            force = case["force"]
            shear = math.hypot(force["V2"], force["V3"])
            moment = math.hypot(force["M2"], force["M3"])
            widths = [web["length_cm"] for web in stories[0].get("settings", {}).get("webs", [])]
            length = max(widths, default=0)
            extent = max(length, moment / (4 * shear) * 100 if shear > 0 else total_height, two_stories)
            base_extent = max(base_extent, min(total_height, extent))
    current = 0.0
    segments = []
    for story in stories:
        height = story["height_cm"]
        required = any(case.get("boundary", {}).get("requires", False) for case in story.get("cases", [])) or current < base_extent
        if required:
            segments.append({"story": story["name"], "from_cm": current, "to_cm": current + height})
            provision = story.get("settings", {}).get("boundary", {})
            supplied = provision.get("height_cm")
            design = story.get("settings", {}).get("reinforcement_mode") == "design"
            story["checks"].append(
                check(
                    "Extensión vertical del borde",
                    True if design else supplied >= height if supplied is not None else None,
                    height,
                    height if design else supplied,
                    "cm",
                    "Altura requerida dimensionada; incluye continuidad desde la base." if design else
                    "Se requiere confinamiento continuo dentro de este piso; incluye extensión desde la base.",
                )
            )
            # A low local demand cannot cancel confinement propagated from the base.
            if not any(case.get("boundary", {}).get("requires", False) for case in story.get("cases", [])):
                story["checks"].append(
                    check(
                        "Confinamiento propagado desde la base", True if design else None,
                        note="Extensión requerida dimensionada; detallar estribos y anclajes en este piso."
                    )
                )
        current += height
        story["state"] = status(story["checks"] + [item for case in story.get("cases", []) for item in case["checks"]])
    wall["boundary_global"] = {"total_height_cm": total_height, "deformation_extension_cm": base_extent, "segments": segments,
                               "base_combinations": base_extents(stories, total_height, two_stories)}
