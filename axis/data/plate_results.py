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
    rows, checks, neutral = [], [], []
    for wall in data.get("walls", []):
        for floor in wall["stories"]:
            for index, case in enumerate(floor.get("cases", []), 1):
                identity = {"Pier": wall["pier"], "Story": floor["name"], "case_id": index, "section": floor["section"]}
                rows.append({**identity, **case["raw_force"], "state": case["state"], "radial_ratio": case.get("radial_ratio")})
                checks.extend({**identity, **item} for item in case["checks"])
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
    for index, (name, section) in enumerate(data.get("sections", {}).items(), 1):
        if "error" not in section:
            for kind in ("nominal", "ultimate"):
                write_csv(path / f"section_{index}_{kind}.csv", [{"section": name, **point} for point in section[kind]])
