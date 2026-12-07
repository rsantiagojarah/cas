"""Plantilla del flujo y ejemplo sintético reproducible; no lee una edificación real."""

import csv
import json
from pathlib import Path


def template():
    return {
        "version": 1,
        "title": "Diseño de placas estructurales",
        "output": "results/placas",
        "source": {"kind": "etabs"},
        "combinations": ["1.4CM+1.7CV", "1.25(CM+CV)+SX", "1.25(CM+CV)+SY", "0.9CM+SX", "0.9CM+SY"],
        "analysis": {"fiber_size_cm": 10, "angles": 24, "stations": 31},
        "sections": {
            "S1": {
                "fc": 210,
                "fy": 4200,
                "es": 2000000,
                "cad": {
                    "path": "placas.dxf",
                    "units": "cm",
                    "rotation_deg": 0,
                    "curve_tolerance_cm": 0.02,
                    "layers": {
                        "concrete": "CAS_CONCRETE_S1",
                        "holes": "CAS_HOLES_S1",
                        "bars": "CAS_BARS_S1",
                        "web_bars": "CAS_WEB_BARS_S1",
                    },
                },
                "checks": {
                    "webs": [
                        {
                            "axis": 2,
                            "length_cm": 120,
                            "thickness_cm": 25,
                            "preliminary_bar_diameter_mm": 16,
                            "horizontal": {"diameter_mm": 9.525, "spacing_cm": 15, "layers": 2},
                        }
                    ]
                },
            }
        },
        "walls": [
            {
                "pier": "MEX-1",
                "axes": {"confirmed": False, "rotation_deg": 0, "d2_m": 0, "d3_m": 0},
                "checks": {"R": 6, "boundary_method": "ESFUERZO", "joint_Av_cm2": None, "joint_normal_kg": 0},
                "stories": [
                    {"name": "Story 1", "height_cm": 300, "elevation_cm": 300, "section": "S1"},
                    {"name": "Azotea", "height_cm": 300, "elevation_cm": 600, "section": "S1"},
                ],
            }
        ],
    }


def write_template(path):
    path = Path(path).resolve()
    if path.exists():
        raise ValueError("La configuración ya existe; no se sobrescribe.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(template(), ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def create_example(folder):
    import ezdxf

    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=False)
    config = template()
    config["analysis"].update(fiber_size_cm=15, angles=12, stations=15)
    config["title"] = "Ejemplo sintético de placa asimétrica — no corresponde a un modelo real"
    config["source"] = {"kind": "csv", "path": "forces.csv", "force_unit": "tf", "length_unit": "m"}
    config["combinations"] = ["U1", "U2"]
    config["walls"][0]["axes"]["confirmed"] = True
    config["walls"][0]["checks"]["joint_Av_cm2"] = 30
    drawing = ezdxf.new("R2010")
    layer = config["sections"]["S1"]["cad"]["layers"]
    for name in layer.values():
        drawing.layers.add(name)
    model = drawing.modelspace()
    model.add_lwpolyline([(0, 0), (80, 0), (80, -5), (120, -5), (120, 25), (0, 25)], close=True, dxfattribs={"layer": layer["concrete"]})
    positions = [(x, y) for x in (4.1, 15, 25.9) for y in (4.1, 20.9)] + [(4.1, 12.5), (25.9, 12.5)]
    positions += [(x, y) for x in (84.1, 94.7, 105.3, 115.9) for y in (-0.9, 20.9)] + [(84.1, 10), (115.9, 10)]
    for x, y in positions:
        model.add_circle((x, y), 1.5875 / 2, dxfattribs={"layer": layer["bars"]})
    for x in (35, 50, 65, 75):
        for y in (4.1, 20.9):
            model.add_circle((x, y), 0.9525 / 2, dxfattribs={"layer": layer["web_bars"]})
    drawing.saveas(folder / "placas.dxf")
    rows = []
    for story in ("Story 1", "Azotea"):
        for combo, sign in (("U1", 1), ("U2", -1)):
            for end, factor in (("Bottom", 1), ("Top", 0.7)):
                rows.append(
                    {
                        "Story": story,
                        "Pier": "MEX-1",
                        "Output Case": combo,
                        "Location": end,
                        "P": -10 if combo == "U1" else -5,
                        "V2": sign * 3,
                        "V3": 0,
                        "T": 0,
                        "M2": sign * 0.1 * factor,
                        "M3": sign * 8 * factor,
                        "Step Type": "",
                        "Step Number": "",
                    }
                )
    with (folder / "forces.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    path = folder / "placas.json"
    path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
