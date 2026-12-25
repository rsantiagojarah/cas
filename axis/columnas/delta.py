"""Magnificación local E.060 10.12.3; los dominios inválidos permanecen sin verificar."""
from axis.columnas.validation import direction_properties, is_pending, key, number, pending, validate_properties
from axis.columnas.magnification import calc_ei as _calc_ei, calc_pc as _calc_pc, calc_delta as _calc_delta
from axis.columnas.demand_magnification import compute_demand_delta
from axis.columnas.limits import minimum_eccentricities
from axis.columnas.validation import DesignFailure, failure, require_verified


def compute_delta(props, cm_results, esfuerzos, segundo_orden, bd_results=None):
    if bd_results is not None:
        return compute_demand_delta(props, cm_results, esfuerzos, segundo_orden, bd_results)
    cm_map = {key(row): row for row in cm_results}
    second = {(*key(row), row["Direction"]): row for row in segundo_orden}
    results = []
    for prop in props:
        identity = key(prop)
        rows = [row for row in esfuerzos if key(row) == identity]
        result = {"Story": prop.get("Story", ""), "Unique_Name": prop["Unique_Name"], "Pu": None,
                  "EI_X": None, "Pc_X": None, "Cm_X": None, "Delta_X": None,
                  "EI_Y": None, "Pc_Y": None, "Cm_Y": None, "Delta_Y": None,
                  "Estado": "VERIFICADO", "Motivo": ""}
        try:
            validate_properties(prop)
            if not rows:
                raise ValueError("Sin demandas axiales para esta columna/piso.")
            if any(is_pending(row) for row in rows):
                raise ValueError(next(row.get("Motivo", "Demanda pendiente") for row in rows if is_pending(row)))
            pu = max(max(0, -number(row.get("P"), "P")) for row in rows) * 1000
            result["Pu"] = pu
            cm = cm_map.get(identity)
            if cm is None or is_pending(cm):
                raise ValueError("Falta un Cm válido para esta columna/piso.")
            orders = {direction: second.get((*identity, direction)) for direction in ("X", "Y")}
            result.update(minimum_eccentricities(prop, orders, pu > 0))
            for direction, inertia in (("X", "Iy"), ("Y", "Ix")):
                ei = _calc_ei(number(prop["Ec"], "Ec"), number(prop.get(inertia, prop.get("I")), inertia), float(prop["Bd"]))
                k, lu = direction_properties(prop, 3 if direction == "X" else 2)
                pc = _calc_pc(ei, k, lu)
                cm_value = number(cm.get(f"Cm_{direction}"), "Cm", positive=True)
                result.update({f"EI_{direction}": ei, f"Pc_{direction}": pc, f"Cm_{direction}": cm_value})
                order = second.get((*identity, direction))
                require_verified(order, "Falta comprobar ejes, estabilidad o esbeltez.")
                calculated = _calc_delta(cm_value, pu, pc)
                if order.get("Arriostrado") != "Si":
                    raise ValueError("Pórtico con traslación: requiere análisis de segundo orden según E.060 10.13.")
                value = 1.0 if order.get("Ignorar_2do_Orden") == "Si" else calculated
                result[f"Delta_{direction}"] = value
        except DesignFailure as exc:
            result.update(failure(exc))
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            result.update(pending(exc))
        results.append(result)
    return results


def _calc_pu_max(esfuerzos):
    """Compresión máxima por UN en kgf; la tracción no magnifica por pandeo."""
    result = {}
    for row in esfuerzos:
        un = row.get("Unique_Name", "")
        result[un] = max(result.get(un, 0), max(0, -number(row.get("P"), "P")) * 1000)
    return result
