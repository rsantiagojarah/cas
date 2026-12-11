"""Mide ambos motores y, opcionalmente, una copia de datos guardados; nunca conecta ETABS/CAD."""
import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
import sys
import tempfile
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from axis.sections.backend import use_backend
from axis.sections.fibers import FiberSection
from axis.sections.models import Section, Bar
from axis.sections.surface import moment_capacities


def capacities():
    section = Section("benchmark", ((((-20, -15), (20, -15), (20, 15), (-20, 15)), ()),),
                      tuple(Bar(x, y, 1.6) for x, y in ((-15, -10), (-15, 10), (15, -10), (15, 10))) + (Bar(12, 0, 2),),
                      210, 4200)
    demands = [(-5-i, a, b, u) for i in range(3) for a, b in ((1, 2), (-2, 1), (-1, -3), (0, -1)) for u in (False, True)]
    times, results = {}, {}
    for backend in ("python", "rust"):
        engine = FiberSection(section, 5, backend=backend)
        # Inicializar el pool nativo fuera de la medición sostenida.
        moment_capacities(engine, demands[:2])
        start = perf_counter()
        results[backend] = moment_capacities(engine, demands)
        times[backend] = perf_counter()-start
    errors = {field: max(abs(a[field]-b[field])/max(abs(a[field]), 1e-12)
                         for a, b in zip(results["python"], results["rust"])) for field in ("c_cm", "moment_tf_m", "phi")}
    if max(errors.values()) > 2e-6:
        raise ValueError("El acelerador no coincide con el motor de referencia.")
    return dict(queries=len(demands), seconds=times, speedup=times["python"]/times["rust"], max_relative_error=errors)


def snapshot(source):
    from axis.application.column_design import run_column_design
    from axis.application.section_surfaces import clear_runtime_cache

    result = {}
    with tempfile.TemporaryDirectory(prefix="cas-native-benchmark-") as directory:
        project = Path(directory) / "project"
        shutil.copytree(Path(source) / "elements", project / "elements")
        for label in ("cold", "warm"):
            clear_runtime_cache()
            stages = {}

            def progress(event):
                if event["phase"] == "done":
                    stages[event["stage"]] = event["seconds"]
                    print(f"{label}: {event['stage']} {event['seconds']:.3f} s", flush=True)
                elif event["phase"] == "progress" and event["completed"] % 250 == 0:
                    print(f"{label}: {event['completed']}/{event['total']}", flush=True)

            start = perf_counter()
            with use_backend("rust"):
                data = run_column_design(project, progress=progress)
            result[label] = dict(seconds=perf_counter()-start, stages=stages, state=data["state"],
                                 columns=len(data["tables"]["resumen_pm"]), demands=len(data["tables"]["verificacion_pm"]),
                                 summary=dict(Counter(r["Estado"] for r in data["tables"]["resumen_pm"])))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, help="Proyecto guardado que se copiará a un directorio temporal")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = {"capacity_batch": capacities()}
    print(json.dumps(result, indent=2), flush=True)
    if args.snapshot:
        result["column_snapshot"] = snapshot(args.snapshot)
    text = json.dumps(result, indent=2, allow_nan=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
