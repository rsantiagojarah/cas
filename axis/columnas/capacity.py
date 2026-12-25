"""Capacidades nominales informativas en extremos; independientes de las demandas de verificación."""
import math
from axis.interaction import InteractionSurface
from axis.columnas.axes import diagram_force
from axis.columnas.extremos import _get_station_data
from axis.columnas.validation import is_pending, key, pending
from axis.columnas.validation import DesignFailure, failure, require_verified


def compute_nominal_moments(esfuerzos_finales, asignaciones, diagramas_nominales, frames=None):
    assignments = {}
    for row in asignaciones:
        assignments.setdefault(str(row.get("Unique_Name", "")).upper(), []).append(row)
    groups, surfaces = {}, {}
    for row in esfuerzos_finales:
        identity = (*key(row), row.get("Output_Case", ""), row.get("Step_Type", ""))
        groups.setdefault(identity, []).append(row)
    results = []
    for (story, un, case, step), rows in groups.items():
        result = {"Story": story, "Unique_Name": rows[0]["Unique_Name"], "Load_Case": case, "Step_Type": step,
                  "Mn2_Inf": None, "Mn3_Inf": None, "Mn2_Sup": None, "Mn3_Sup": None,
                  "Estado": "VERIFICADO", "Motivo": ""}
        try:
            for row in rows:
                require_verified(row, "Solicitaciones o magnificación pendientes.")
            if any(is_pending(row) for row in rows):
                raise ValueError("Solicitaciones o magnificación pendientes.")
            matches = assignments.get(un, [])
            if len(matches) != 1:
                raise ValueError("Asignación nominal ausente o duplicada.")
            assignment = matches[0]
            name = assignment.get("Diagrama_Nominal", "")
            if not diagramas_nominales.get(name):
                raise ValueError("Falta superficie nominal.")
            if name not in surfaces:
                surfaces[name] = InteractionSurface(diagramas_nominales[name])
            surface = surfaces[name]
            inf, sup = _get_station_data(rows)
            if inf is None or sup is None:
                raise ValueError("Extremos de columna incompletos.")
            frame = (frames or {}).get(str(rows[0]["Unique_Name"]), {})
            matrix = frame.get("matrix", [])
            if matrix and float(matrix[6]) < 0:
                inf, sup = sup, inf
            for label, demand in (("Inf", inf), ("Sup", sup)):
                p, m2, m3 = diagram_force(assignment, demand["pu"], demand["m2"], demand["m3"])
                result[f"Mn2_{label}"] = _get_mn(surface, p, m2, "m2") if m2 else 0
                result[f"Mn3_{label}"] = _get_mn(surface, p, m3, "m3") if m3 else 0
                if result[f"Mn2_{label}"] is None or result[f"Mn3_{label}"] is None:
                    raise ValueError("Capacidad nominal fuera del dominio o dirección no cubierta.")
        except DesignFailure as exc:
            result.update(failure(exc))
        except Exception as exc:
            result.update(pending(exc))
        results.append(result)
    return results


def _get_mn(surface, pu, m_val, axis):
    if m_val is None or abs(float(m_val)) < 1e-6:
        return None
    m = float(m_val)
    angle = (90 if m >= 0 else 270) if axis == "m2" else (0 if m >= 0 else 180)
    try:
        value = surface.get_moment_nominal(pu, angle)
        return abs(value) if m >= 0 else -abs(value)
    except ValueError:
        return None
