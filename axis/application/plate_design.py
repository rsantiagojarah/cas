"""Diseño en lote, aislando errores de una placa y preservando cada fila de demanda."""

from axis.core.exceptions import InvalidInput
from axis.data.wall_forces import normalize_pier_forces, coverage_issues
from axis.application.plate_inputs import physical_stories, settings_for, transform_force
from axis.muros.plate_cases import verify_case
from axis.muros.plate_webs import check, status
from axis.muros.plate_boundaries import global_boundaries
from axis.application.plate_axes import resolve_axes
from axis.application.plate_demands import pending_demand
from axis.muros.plate_envelopes import independent_bounds
from axis.muros.plate_stages import stage_results
from axis.application.plate_capacity_height import capacity_heights
from copy import deepcopy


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
            try:
                heights = capacity_heights(config, wall, floors, frame, sections, source_meta)
            except (ValueError, KeyError, TypeError, InvalidInput):
                heights = {}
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
                    records = frame[frame["Story"].astype(str) == floor["name"]].to_dict("records")
                    if not records:
                        raise ValueError("Piso configurado sin fuerzas ETABS de diseño.")
                    settings = settings_for(config, wall, floor, floors, source_meta)
                    missing = coverage_issues(records, config["combinations"], settings["design_locations"])
                    story["checks"].append(check("Cobertura combinaciones y extremos", None if missing else True, note="; ".join(missing)))
                    axes = floor.get("axes", wall.get("axes", {}))
                    story["cases"] = [pending_demand(force, axes) for force in records]
                    bundle = sections[floor["section"]]
                    if "error" in bundle:
                        raise ValueError(bundle["error"])
                    if settings.get("reinforcement_mode") == "design":
                        start = sum(f["height_cm"] for f in floors if f["elevation_cm"] < floor["elevation_cm"])
                        settings["capacity_active_axes"] = {axis: start < height - 1e-8 for axis, height in heights.items()}
                        settings["capacity_heights_cm"] = heights
                    story.update(axes=axes, settings=settings)
                    envelope_cache = {}
                    for index, force in enumerate(records):
                        reference = axes
                        try:
                            reference = resolve_axes(axes, config, wall, floor, force, bundle, source_meta)
                            transformed = transform_force(force, reference)
                            if force["Location"] not in settings["design_locations"]:
                                story["cases"][index] = dict(raw_force=dict(force), force=transformed, display_force=transformed,
                                                            display_reference="confirmed", axes=reference, checks=[],
                                                            reference_only=True, state="REFERENCIA",
                                                            note="Extremo conservado como referencia; fuera del filtro de diseño original.")
                                continue
                            bounds = independent_bounds(force, records, reference)
                            key = None
                            if bounds and bounds.get("complete") and settings.get("reinforcement_mode") == "design":
                                key = (force["Output Case"], force["Location"], tuple((k, tuple(v)) for k, v in bounds["ranges"].items()))
                            if key is not None and key in envelope_cache:
                                result = deepcopy(envelope_cache[key])
                                result["force"] = dict(transformed)
                            else:
                                result = verify_case(bundle["engine"], transformed, settings, bundle["surface"],
                                                     bundle["capacity_cache"], bundle.get("surface_accuracy"), bounds)
                                if key is not None:
                                    envelope_cache[key] = deepcopy(result)
                            result.update(raw_force=dict(force), display_force=transformed, display_reference="confirmed", axes=reference)
                            if reference.get("source") == "section_designer":
                                result["checks"].append(
                                    check(
                                        "Concordancia de orientación con el pier analítico",
                                        True if reference.get("model_orientation_checked") else None,
                                    )
                                )
                                result["state"] = status(result["checks"])
                        except (ValueError, KeyError, TypeError, InvalidInput) as exc:
                            result = pending_demand(force, reference, str(exc))
                            if force["Location"] not in settings["design_locations"]:
                                result.update(reference_only=True, additional_checks=result["checks"], checks=[], state="REFERENCIA")
                        story["cases"][index] = result
                    all_checks = story["checks"] + [item for case in story["cases"] for item in case["checks"]]
                    story["state"] = status(all_checks)
                except (ValueError, KeyError, TypeError, InvalidInput) as exc:
                    for case in story["cases"]:
                        if "force" not in case:
                            case["checks"] = [check("Datos y correspondencia", None, note=str(exc))]
                    story["checks"].append(check("Datos y correspondencia", None, note=str(exc)))
                    story["state"] = status(story["checks"] + [item for case in story["cases"] for item in case["checks"]])
            global_boundaries(output)
            for story in output["stories"]:
                story["workflow"] = stage_results(story)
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
