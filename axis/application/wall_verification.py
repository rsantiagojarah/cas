"""Obtención de datos guardados para la verificación, sin acceder a COM."""

from axis.core.database import read_csv, read_json
from axis.muros.verification import verify_interaction
from axis.muros.cases import evaluate_cases
from axis.data.wall_forces import coverage_issues


def evaluate_from_project(result, floors, wall_def, project, forces=None):
    if forces is None or project is None:
        return result
    records = forces.to_dict("records") if hasattr(forces, "to_dict") else list(forces)
    assignments = read_csv(project, "muro_asignaciones")
    assignment = next((a for a in assignments if a.get("muro") == result["nombre"]), {})
    # El mapeo viene del orden físico usado al importar, no de los dígitos del nombre.
    mapping = {str(p.get("Story", p.get("story", ""))): int(p["piso"]) for p in floors}
    diagrams = read_json(project, "diagramas.json") or {}
    result = evaluate_cases(result, floors, records, assignment, diagrams, wall_def)
    result = verify_interaction(result, records, assignment, diagrams, wall_def, mapping)
    missing = coverage_issues(records)
    result["pm_diagnosticos"].extend(missing)
    if missing:
        result["diseno_ok"] = False
        if result.get("estado_diseno") != "NO CUMPLE":
            result["estado_diseno"] = "SIN VERIFICAR"
    return result
