"""Verificación del resultado persistible; el informe no modifica capacidades ni estados."""

from copy import deepcopy
import math
from axis.interaction import InteractionSurface
from axis.muros.checks import cracking_moment
from axis.muros.coordinates import assignment_transform, transform_demand
from axis.muros.models import WallGeometry, WallMaterials
from axis.muros.status import story_status, design_status


def aggregate_status(result):
    stories = result.get("pisos", [])
    required = ("geometry_ok", "flexion_ok", "corte_ok", "vn_limit_ok", "cracking_ok", "junta_ok", "borde_evaluado")
    for story in stories:
        checks = [story.get(k) for k in required]
        checks.append(story.get("compresion_ok", True))
        checks.append(story.get("corte_capacidad_evaluada", True))
        story["diseno_ok"] = all(v is True for v in checks if v is not None)
        story["diseno_ok"] &= all(story.get(k) is True for k in required)
        story["estado_diseno"] = story_status(story)
    global_boundary = result.get("borde_global_detalle") or {}
    result["diseno_ok"] = bool(stories) and all(p["diseno_ok"] for p in stories)
    result["diseno_ok"] &= global_boundary.get("evaluated", True)
    result["estado_diseno"] = design_status(result)
    return result


def verify_interaction(result, forces, assignment, diagrams, wall_def, story_map):
    result = deepcopy(result)
    result["pm_resultados"] = []
    result["pm_diagnosticos"] = []
    nominal_name = assignment.get("Diagrama_Nominal", "")
    ultimate_name = assignment.get("Diagrama_Ultimo", "") or nominal_name
    try:
        transform = assignment_transform(assignment)
        points = diagrams.get(f"{ultimate_name}_ultimo")
        if not points:
            raise ValueError("Falta el diagrama último; no se sustituye por el nominal.")
        surface = InteractionSurface(points)
    except ValueError as exc:
        result["pm_diagnosticos"].append(str(exc))
        for story in result["pisos"]:
            story.update(flexion_ok=False, flexion_evaluada=False, flexion_fuente="PMM_pendiente")
        return aggregate_status(result)
    nominal = None
    try:
        nominal_points = diagrams.get(f"{nominal_name}_nominal")
        if nominal_points:
            nominal = InteractionSurface(nominal_points)
    except ValueError as exc:
        result["pm_diagnosticos"].append(f"Nominal: {exc}")
    geometry = WallGeometry(1, float(wall_def["lm"]), float(wall_def["t"]))
    materials = WallMaterials(float(wall_def["fc"]), float(wall_def["fy"]), float(wall_def["fyt"]))
    grouped = {}
    for force in forces:
        story_id = story_map.get(str(force["Story"]))
        if story_id is None:
            result["pm_diagnosticos"].append(f"Piso sin correspondencia: {force['Story']}")
            continue
        p, m2, m3 = (float(force[key]) for key in ("P", "M2", "M3"))
        row = {key: force.get(key) for key in ("Story", "Output Case", "Location", "Step Type", "Step Number", "P", "M2", "M3")}
        row["piso"] = story_id
        if str(force.get("Step Type", "")).strip().lower() in ("max", "min"):
            row.update(
                Ratio=None,
                Estado="SIN VERIFICAR",
                agrietamiento_ok=False,
                diagnostico="Envolvente sin correlación PMM: no se inventan signos ni simultaneidad.",
            )
            grouped.setdefault(story_id, []).append(row)
            result["pm_resultados"].append(row)
            continue
        try:
            pu, mu2, mu3 = transform_demand(p, m2, m3, **transform)
            ratio = surface.demand_ratio(pu, mu2, mu3)
            direction = math.degrees(math.atan2(mu2, mu3))
            capacity = surface.get_moment_nominal(pu, direction) if math.isfinite(ratio) else 0.0
            mcr = cracking_moment(geometry, materials, pu * 1000) / 100000
            row.update(
                P_diagrama=pu,
                M2_diagrama=mu2,
                M3_diagrama=mu3,
                Ratio=ratio if math.isfinite(ratio) else None,
                Estado="CUMPLE" if ratio <= 1 + 1e-9 else "NO CUMPLE",
                Capacidad=capacity,
                Mcr=mcr,
                agrietamiento_ok=capacity >= mcr,
            )
            if nominal is not None:
                try:
                    row["Mn"] = nominal.get_moment_nominal(pu, direction)
                except ValueError as exc:
                    row["nominal_diagnostico"] = str(exc)
        except ValueError as exc:
            row.update(Ratio=None, Estado="SIN VERIFICAR", diagnostico=str(exc), agrietamiento_ok=False)
        grouped.setdefault(story_id, []).append(row)
        result["pm_resultados"].append(row)
    for story in result["pisos"]:
        demands = grouped.get(int(story["piso"]), [])
        evaluated = bool(demands) and all(r["Estado"] != "SIN VERIFICAR" for r in demands)
        story.update(
            flexion_evaluada=evaluated,
            flexion_fuente="ETABS_PMM",
            flexion_ok=evaluated and all(r["Estado"] == "CUMPLE" for r in demands),
            cracking_ok=all(r["agrietamiento_ok"] for r in demands) if evaluated else None,
        )
        story["pm_cobertura"] = len(demands)
    if result["pm_diagnosticos"]:
        for story in result["pisos"]:
            story["flexion_ok"] = False
    result["transformacion_diagrama"] = transform
    return aggregate_status(result)
