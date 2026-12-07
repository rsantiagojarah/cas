"""Diseño en lote, aislando errores de una placa y preservando cada fila de demanda."""

from axis.core.exceptions import InvalidInput
from axis.data.wall_forces import normalize_pier_forces, coverage_issues
from axis.application.plate_inputs import physical_stories, settings_for, transform_force
from axis.muros.plate_cases import verify_case
from axis.muros.plate_webs import check, status
from axis.muros.plate_boundaries import global_boundaries


def design_plates(config, raw_forces, source_meta, sections):
    walls = []
    for wall in config["walls"]:
        output = {"pier": wall["pier"], "stories": [], "diagnostics": []}
        walls.append(output)
        try:
            floors = physical_stories(wall, source_meta)
            frame = normalize_pier_forces(raw_forces, wall["pier"], config["combinations"])
            expected = {f["name"] for f in floors}
            unexpected = set(frame["Story"].astype(str)) - expected
            if unexpected:
                output["diagnostics"].append(f"Pisos ETABS sin asignación CAD: {sorted(unexpected)}")
            for floor in floors:
                story = {
                    "name": floor["name"],
                    "section": floor["section"],
                    "height_cm": floor["height_cm"],
                    "elevation_cm": floor["elevation_cm"],
                    "cases": [],
                    "checks": [],
                }
                output["stories"].append(story)
                try:
                    bundle = sections[floor["section"]]
                    if "error" in bundle:
                        raise ValueError(bundle["error"])
                    records = frame[frame["Story"].astype(str) == floor["name"]].to_dict("records")
                    if not records:
                        raise ValueError("Piso configurado sin fuerzas ETABS de diseño.")
                    missing = coverage_issues(records, config["combinations"])
                    story["checks"].append(check("Cobertura combinaciones y extremos", None if missing else True, note="; ".join(missing)))
                    axes = floor.get("axes", wall.get("axes", {}))
                    settings = settings_for(config, wall, floor, floors)
                    story.update(axes=axes, settings=settings)
                    for force in records:
                        transformed = transform_force(force, axes)
                        result = verify_case(bundle["engine"], transformed, settings, bundle["surface"], bundle["capacity_cache"])
                        result["raw_force"] = dict(force)
                        story["cases"].append(result)
                    all_checks = story["checks"] + [item for case in story["cases"] for item in case["checks"]]
                    story["state"] = status(all_checks)
                except (ValueError, KeyError, TypeError, InvalidInput) as exc:
                    story["checks"].append(check("Datos y correspondencia", None, note=str(exc)))
                    story["state"] = status(story["checks"] + [item for case in story["cases"] for item in case["checks"]])
            global_boundaries(output)
            summary = [
                check(f["name"], True if f["state"] == "CUMPLE" else (False if f["state"] == "NO CUMPLE" else None))
                for f in output["stories"]
            ]
            if output["diagnostics"]:
                summary.append(check("Correspondencia", None))
            output["state"] = status(summary)
        except (ValueError, KeyError, TypeError, InvalidInput) as exc:
            output.update(state="SIN VERIFICAR")
            output["diagnostics"].append(str(exc))
    return walls
