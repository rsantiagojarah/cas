"""Verificación PMM completa: datos ausentes permanecen visibles y no producen aprobaciones."""
import math
from copy import deepcopy
from axis.interaction import InteractionSurface
from axis.columnas.axes import diagram_force
from axis.columnas.demands import design_vectors, index_envelopes
from axis.columnas.validation import is_pending, key, number, pending
from axis.columnas.validation import DesignFailure, failure, require_verified
from axis.columnas.capacity_batches import prepare_capacities


def compute_pm_verification(esfuerzos_finales, asignaciones, diagramas_nominales, diagramas_ultimos,
                            props=None, fiber_sections=None, *, progress=None):
    assignments = {}
    for assignment in asignaciones:
        assignments.setdefault(str(assignment.get("Unique_Name", "")).strip().upper(), []).append(assignment)
    available = None if props is None else {key(prop) for prop in props}
    surfaces, results = {}, []
    groups = index_envelopes(esfuerzos_finales)
    prepare_capacities(esfuerzos_finales, assignments, groups, fiber_sections or {})
    evaluated, rejected = {}, {}
    for row in esfuerzos_finales:
        identity = key(row)
        result = {"Story": row.get("Story", ""), "Unique_Name": row.get("Unique_Name", ""),
                  "Load_Case": row.get("Output_Case", row.get("Output Case", "")),
                  "Station": row.get("Station", ""), "Step_Type": row.get("Step_Type", ""),
                  "Step_Number": row.get("Step_Number", ""), "Pu": row.get("P"), "M2": row.get("M2"), "M3": row.get("M3"),
                  "Mu_Equiv": None, "Cap_Ultima": None, "Ratio": None, "P_En_Rango": "", "Cumple": "SV",
                  "Estado": "SIN VERIFICAR", "Motivo": "", "Raw_P": row.get("P"), "Raw_M2": row.get("M2"),
                  "Raw_M3": row.get("M3"), "Plot_P": None, "Plot_M2": None, "Plot_M3": None, "Plot_Ratio": None, "Design_Cases": [], "Metodo": ""}
        try:
            if available is not None and identity not in available:
                raise ValueError("Sin propiedades para la columna/piso.")
            require_verified(row, "Magnificación pendiente.")
            matches = assignments.get(identity[1], [])
            if len(matches) != 1:
                raise ValueError("Falta asignación de diagramas o existen asignaciones duplicadas.")
            assignment = matches[0]
            name = str(assignment.get("Diagrama_Ultimo") or assignment.get("Diagrama_Nominal") or "").strip()
            bundle = (fiber_sections or {}).get(name)
            if bundle is not None and bundle.get("error"):
                raise ValueError(bundle["error"])
            points = diagramas_ultimos.get(name)
            if not points:
                raise ValueError("Falta la superficie de diseño; la nominal no la sustituye.")
            if name not in surfaces:
                surfaces[name] = InteractionSurface(points)
            surface = surfaces[name]
            vectors, method = design_vectors(row, esfuerzos_finales, groups=groups)
            plot = diagram_force(assignment, number(row.get("P"), "P"), number(row.get("M2"), "M2"), number(row.get("M3"), "M3"))
            plot_ratio = surface.demand_ratio(*plot)
            result.update(Plot_P=plot[0], Plot_M2=plot[1], Plot_M3=plot[2],
                          Plot_Ratio="inf" if math.isinf(plot_ratio) else plot_ratio)
            evaluations = []
            for vector in vectors:
                p, m2, m3 = diagram_force(assignment, *vector)
                query = (name, p, m2, m3)
                if query in rejected:
                    raise ValueError(rejected[query])
                if query in evaluated:
                    evaluations.append(deepcopy(evaluated[query]))
                    continue
                in_range = surface.pu_en_rango(p)
                moment = math.hypot(m2, m3)
                angle = math.degrees(math.atan2(m2, m3)) % 360
                capacity = surface.get_moment_nominal(p, angle) if in_range else None
                ratio = surface.demand_ratio(p, m2, m3) if in_range else math.inf
                fiber = {}
                if bundle is not None and in_range:
                    from axis.columnas.fiber_capacity import verify_fiber_point

                    try:
                        fiber = verify_fiber_point(bundle, p, m2, m3, ratio, capacity)
                    except ValueError as exc:
                        rejected[query] = str(exc)
                        raise
                evaluations.append({"Fibers": fiber, "Pu": p, "M2": m2, "M3": m3, "Mu_Equiv": moment, "Cap_Ultima": capacity,
                                    "Ratio": "inf" if math.isinf(ratio) else ratio, "P_En_Rango": "Si" if in_range else "No"})
                evaluated[query] = deepcopy(evaluations[-1])
            worst = max(evaluations, key=lambda r: _ratio_float(r["Ratio"]))
            result.update(worst, Design_Cases=evaluations, Metodo=method, Motivo="")
            passes = _ratio_float(worst["Ratio"]) <= 1
            result.update(Cumple="Si" if passes else "No", Estado="CUMPLE" if passes else "NO CUMPLE")
        except DesignFailure as exc:
            result.update(failure(exc), Cumple="No")
        except Exception as exc:
            result.update(pending(exc))
        results.append(result)
        if progress is not None and (len(results) % 25 == 0 or len(results) == len(esfuerzos_finales)):
            progress(len(results), len(esfuerzos_finales))
    return results


def _ratio_float(value):
    try:
        result = float(value)
        return result if not math.isnan(result) else math.inf
    except (TypeError, ValueError):
        return math.inf


def compute_pm_summary(verificacion):
    groups = {}
    for row in verificacion:
        groups.setdefault(key(row), []).append(row)
    summary = []
    for (story, un), rows in groups.items():
        unknown = [r for r in rows if is_pending(r) or r.get("Cumple") not in ("Si", "No")]
        checked = [r for r in rows if r not in unknown]
        failing = [r for r in checked if r["Cumple"] == "No"]
        ratio = max((_ratio_float(r["Ratio"]) for r in checked if r.get("Ratio") is not None), default=None)
        state = "NO CUMPLE" if failing else "SIN VERIFICAR" if unknown else "CUMPLE"
        governing = max(checked, key=lambda r: _ratio_float(r["Ratio"])) if checked else {}
        summary.append({"Story": story, "Unique_Name": rows[0].get("Unique_Name", un),
                        "Ratio_Max": "inf" if ratio is not None and math.isinf(ratio) else ratio,
                        "Cumple": "No" if failing else "SV" if unknown else "Si", "Estado": state,
                        "Motivo": "; ".join(dict.fromkeys(r.get("Motivo", "") for r in [*failing, *unknown] if r.get("Motivo"))),
                        "Pendientes": len(unknown), "Station": governing.get("Station", ""),
                        "Load_Case": governing.get("Load_Case", ""), "Step_Type": governing.get("Step_Type", "")})
    return sorted(summary, key=lambda r: -_ratio_float(r["Ratio_Max"]))
