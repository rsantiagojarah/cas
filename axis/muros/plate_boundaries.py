"""Extensión vertical del confinamiento: demanda gobernante y continuidad entre pisos."""

import math
from axis.muros.plate_webs import check, status


def global_boundaries(wall):
    stories = wall["stories"]
    if not stories:
        return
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
            story["checks"].append(
                check(
                    "Extensión vertical del borde",
                    supplied >= height if supplied is not None else None,
                    height,
                    supplied,
                    "cm",
                    "Se requiere confinamiento continuo dentro de este piso; incluye extensión desde la base.",
                )
            )
            # A low local demand cannot cancel confinement propagated from the base.
            if not any(case.get("boundary", {}).get("requires", False) for case in story.get("cases", [])):
                story["checks"].append(
                    check(
                        "Confinamiento propagado desde la base", None, note="Verificar longitud, estribos y anclajes también en este piso."
                    )
                )
        current += height
        story["state"] = status(story["checks"] + [item for case in story.get("cases", []) for item in case["checks"]])
    wall["boundary_global"] = {"total_height_cm": total_height, "deformation_extension_cm": base_extent, "segments": segments}
