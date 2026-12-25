"""Contrasta Rust con superficies ya guardadas, sin conectar aplicaciones ni cambiar el proyecto."""
import argparse
import json
import math
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from axis.sections.models import Section, Bar
from axis.sections.fibers import FiberSection
from axis.sections.axial import axial_state


def validate(project):
    elements = Path(project) / "elements"
    metadata = json.loads((elements / "col_fibers.json").read_text(encoding="utf-8"))
    diagrams = json.loads((elements / "diagramas.json").read_text(encoding="utf-8"))
    count, axial_count, max_vector, max_c, max_phi = 0, 0, 0.0, 0.0, 0.0
    for name, entry in metadata["sections"].items():
        definition = dict(entry["definition"])
        definition["bars"] = tuple(Bar(**bar) for bar in definition["bars"])
        engine = FiberSection(Section(**definition), metadata["config"]["analysis"].get("fiber_size_cm", 10), backend="rust")
        for ultimate, suffix in ((False, "_nominal"), (True, "_ultimo")):
            points = diagrams[name + suffix]
            scales = np.maximum(np.max(np.abs([[p["p"], p["m2"], p["m3"]] for p in points]), axis=0), 1)
            for index, point in enumerate(points):
                angle = math.radians(point["angle"])
                c = point.get("c_cm")
                state = engine.state(c, angle, ultimate) if c is not None else axial_state(engine, point["p"], angle, ultimate)
                reference = np.array([point["p"], point["m2"], point["m3"]])
                max_vector = max(max_vector, float(np.max(np.abs(state["vector"]-reference)/scales)))
                if point.get("phi") is not None:
                    max_phi = max(max_phi, abs(state["phi"]-point["phi"]))
                if c is not None and index % max(1, len(points)//20) == 0:
                    solved = axial_state(engine, point["p"], angle, ultimate)
                    max_c = max(max_c, abs(solved["c_cm"]-c)/max(abs(c), 1e-12))
                    axial_count += 1
                count += 1
    if max_vector > 1e-8 or max_c > 1e-6 or max_phi > 1e-8:
        raise ValueError(f"Diferencia con superficies guardadas: vector={max_vector}, c={max_c}, phi={max_phi}.")
    return dict(points=count, independent_axial_samples=axial_count, max_scaled_vector_error=max_vector,
                max_relative_c_error=max_c, max_absolute_phi_error=max_phi, status="equivalent",
                reference=str(elements), connects_etabs=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    text = json.dumps(validate(args.project), indent=2, allow_nan=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
