"""Predimensionamiento por núcleo/piso desde fuerzas firmadas y direcciones declaradas."""

import math
from axis.core.exceptions import InvalidInput
from axis.engine.engine import run
from axis.data.wall_forces import normalize_pier_forces
from axis.application.plate_inputs import physical_stories, settings_for, transform_force
from axis.application.plate_axes import resolve_axes


def predimension_plates(config, forces, metadata):
    rows, errors = [], []
    for wall in config["walls"]:
        try:
            floors = physical_stories(wall, metadata)
            frame = normalize_pier_forces(forces, wall["pier"], config["combinations"])
            for floor in floors:
                axes = floor.get("axes", wall.get("axes", {}))
                records = []
                for row in frame[frame["Story"].astype(str) == floor["name"]].to_dict("records"):
                    reference = (
                        resolve_axes(axes, config, wall, floor, row, None, metadata, preliminary=True)
                        if axes.get("mode") == "section_designer"
                        else axes
                    )
                    records.append(transform_force(row, reference))
                if not records:
                    raise ValueError(f"Sin demandas para {floor['name']}")
                settings = settings_for(config, wall, floor, floors, metadata)
                for web in settings.get("webs", []):
                    axis = int(web["axis"])
                    key = "M3" if axis == 2 else "M2"
                    critical = max(records, key=lambda row: abs(row[key]))
                    moment = abs(float(critical[key]))
                    length = float(web["length_cm"]) / 100
                    fy = float(config["sections"][floor["section"]]["fy"])
                    if moment > 0:
                        result = run(
                            "predimension",
                            "muro_nucleo",
                            {
                                "L": length,
                                "fy": fy,
                                "phi": 0.90,
                                "niveles": [{"nivel": floor["name"], "hm": settings["remaining_height_cm"] / 100, "Mu": moment}],
                            },
                        )["resultados"][0]
                    else:
                        result = {
                            "As": 0.0,
                            "Mu": 0.0,
                            "H_total": settings["remaining_height_cm"] / 100,
                            "tipo_muro": "Sin momento en esta dirección; acero mínimo se verifica después.",
                        }
                    diameter = float(web.get("preliminary_bar_diameter_mm", 16))
                    if not math.isfinite(diameter) or diameter <= 0:
                        raise ValueError("Diámetro preliminar inválido.")
                    rows.append(
                        {
                            "pier": wall["pier"],
                            "Story": floor["name"],
                            "axis": axis,
                            "section": floor["section"],
                            **result,
                            "fy_kg_cm2": fy,
                            "diameter_mm": diameter,
                            "bars_per_core": math.ceil(result["As"] / (math.pi * (diameter / 10) ** 2 / 4)),
                            "Output Case": critical["Output Case"],
                            "Location": critical["Location"],
                            "signed_moment_tf_m": critical[key],
                            "P_tf": critical["P"],
                            "height_cm": floor["height_cm"],
                        }
                    )
        except (ValueError, KeyError, TypeError, InvalidInput) as exc:
            errors.append({"pier": wall["pier"], "error": str(exc)})
    return {"rows": rows, "errors": errors, "scope": "Predimensionamiento por núcleo; no es comprobación final PMM ni diseño de anclajes."}
