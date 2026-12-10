"""Persistencia auditable por corrida; JSON estricto y CSV separados de las entradas."""

import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import uuid


def new_run(base, config, stage):
    root = (Path(base) / config.get("output", "results/placas")).resolve()
    path = root / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "_" + stage + "_" + uuid.uuid4().hex[:8])
    path.mkdir(parents=True, exist_ok=False)
    return path


def serializable(value):
    if hasattr(value, "tolist"):
        return serializable(value.tolist())
    if isinstance(value, dict):
        return {key: serializable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serializable(item) for item in value]
    return value


def write_json(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(serializable(value), ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    temporary.replace(path)


def write_csv(path, rows):
    fields = list(dict.fromkeys(key for row in rows for key in row))
    if not fields:
        return
    with Path(path).open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


def export_tables(path, data):
    from axis.data.plate_detail_export import detail_records

    rows, checks, neutral, additional, subcombinations = [], [], [], [], []
    for wall in data.get("walls", []):
        for floor in wall["stories"]:
            for index, case in enumerate(floor.get("cases", []), 1):
                identity = {"Pier": wall["pier"], "Story": floor["name"], "case_id": index, "section": floor["section"]}
                display = case.get("display_force", case.get("force", {}))
                axes = case.get("axes", {})
                rows.append(
                    {
                        **identity,
                        **case["raw_force"],
                        "state": case["state"],
                        "radial_ratio": case.get("radial_ratio"),
                        "display_reference": case.get("display_reference"),
                        "display_P_tf": display.get("P"),
                        "display_M2_tf_m": display.get("M2"),
                        "display_M3_tf_m": display.get("M3"),
                        "axes_source": axes.get("source"),
                        "rotation_deg": axes.get("rotation_deg"),
                        "d2_m": axes.get("d2_m"),
                        "d3_m": axes.get("d3_m"),
                        "placement_rotation_deg": axes.get("placement_rotation_deg"),
                        "model_orientation_checked": axes.get("model_orientation_checked"),
                    }
                )
                checks.extend({**identity, **item} for item in case["checks"])
                additional.extend({**identity, **item} for item in case.get("additional_checks", []))
                for sub_id, subcase in enumerate(case.get("design_cases", []), 1):
                    subcombinations.append({**identity, "subcombination": sub_id, **subcase["force"],
                                            "state": subcase["state"], "radial_ratio": subcase.get("radial_ratio"),
                                            "c_nominal_cm": subcase.get("c_nominal", {}).get("c_cm"),
                                            "physical_simultaneity": False})
                c = case.get("c_nominal", {})
                demand = case.get("neutral_at_demand", {})
                neutral.append(
                    {
                        **identity,
                        "c_nominal_cm": c.get("c_cm"),
                        "normal_nominal_deg": c.get("normal_angle_deg"),
                        "c_demand_cm": demand.get("c_cm"),
                        "normal_demand_deg": demand.get("normal_angle_deg"),
                        "demand_evaluated": demand.get("evaluated"),
                        "demand_diagnostic": demand.get("reason", ""),
                    }
                )
    write_csv(path / "demandas_verificadas.csv", rows)
    write_csv(path / "controles.csv", checks)
    write_csv(path / "ejes_neutros.csv", neutral)
    write_csv(path / "controles_adicionales.csv", additional)
    write_csv(path / "subcombinaciones_diseno.csv", subcombinations)
    for name, records in detail_records(data).items():
        columns = list(dict.fromkeys(key for record in records for key in record))
        write_csv(path / f"{name}.csv", [{key: record.get(key) for key in columns} for record in records])
    for index, (name, section) in enumerate(data.get("sections", {}).items(), 1):
        if "error" not in section:
            for kind in ("nominal", "ultimate"):
                write_csv(path / f"section_{index}_{kind}.csv", [{"section": name, **point} for point in section[kind]])
