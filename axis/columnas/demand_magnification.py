"""Magnificación asociada a cada demanda, con Bd/EI propios y cotas completas para Max/Min."""
from axis.columnas.demands import case_key, demand_key, envelope_key, index_envelopes
from axis.columnas.magnification import calc_delta, calc_ei, calc_pc
from axis.columnas.sustained import bd_index
from axis.columnas.validation import direction_properties, is_pending, key, number, pending, validate_properties
from axis.columnas.validation import DesignFailure, failure, require_verified
from axis.columnas.limits import minimum_eccentricities


def governing_bd(row, factors, *, groups=None):
    current = factors.get(demand_key(row))
    if current is None:
        raise ValueError("Falta Bd asociado a esta demanda.")
    if str(row.get("Step_Type", "")).strip().upper() in ("MAX", "MIN"):
        related = (groups.get(envelope_key(row), []) if groups is not None
                   else [value for value in factors.values() if envelope_key(value) == envelope_key(row)])
        steps = [str(value.get("Step_Type", "")).strip().upper() for value in related]
        if sorted(steps) != ["MAX", "MIN"]:
            raise ValueError("Max/Min incompleto o duplicado para magnificación con Bd automático.")
        if any(is_pending(value) for value in related):
            raise ValueError("Bd pendiente en uno de los extremos de la envolvente.")
        # Para la misma componente sostenida, Pu/Pc es proporcional a Pu + Pu_sost.
        # La mayor compresión acota ambos momentos; no se atribuye simultaneidad a los extremos.
        current = max(related, key=lambda value: number(value.get("Pu_total_tf"), "Pu", nonnegative=True))
    if is_pending(current):
        raise ValueError(current.get("Motivo", "Bd pendiente."))
    return current


def compute_demand_delta(props, cm_results, esfuerzos, segundo_orden, bd_results):
    properties = {key(prop): prop for prop in props}
    cm_values = {case_key(row): row for row in cm_results}
    stability = {(*key(row), row["Direction"]): row for row in segundo_orden}
    factors = bd_index(bd_results)
    groups = index_envelopes(factors.values())
    results = []
    for row in esfuerzos:
        result = {name: row.get(name, "") for name in ("Story", "Unique_Name", "Station", "Output_Case", "Step_Type", "Step_Number")}
        result.update(Bd=None, Bd_Source="", Pu_sost_tf=None, Pu=None,
                      EI_X=None, Pc_X=None, Cm_X=None, Delta_X=None, EI_Y=None, Pc_Y=None, Cm_Y=None, Delta_Y=None,
                      Estado="VERIFICADO", Motivo="")
        try:
            if is_pending(row):
                raise ValueError(row.get("Motivo", "Demanda pendiente."))
            prop = properties.get(key(row))
            if prop is None:
                raise ValueError("Sin propiedades para la columna/piso.")
            validate_properties(prop)
            factor = governing_bd(row, factors, groups=groups)
            pu = number(factor.get("Pu_total_tf"), "Pu", nonnegative=True) * 1000
            result.update(Bd=factor.get("Bd"), Bd_Source=factor["Bd_Source"], Pu_sost_tf=factor.get("Pu_sost_tf"), Pu=pu,
                          Governing_Step=factor.get("Step_Type", ""))
            cm = cm_values.get(case_key(row))
            if cm is None or is_pending(cm):
                raise ValueError("Falta Cm para la combinación/estado de esta demanda.")
            orders = {direction: stability.get((*key(row), direction)) for direction in ("X", "Y")}
            result.update(minimum_eccentricities(prop, orders, pu > 0))
            for direction, inertia, axis in (("X", "Iy", 3), ("Y", "Ix", 2)):
                order = stability.get((*key(row), direction))
                require_verified(order, "Falta comprobar ejes, estabilidad o esbeltez.")
                if order.get("Arriostrado") != "Si":
                    raise ValueError("Bd axial y δns requieren pórtico arriostrado; verificación con traslación pendiente.")
                cm_value = number(cm.get(f"Cm_{direction}"), "Cm", positive=True)
                result[f"Cm_{direction}"] = cm_value
                if pu == 0:
                    result[f"Delta_{direction}"] = 1.0
                    continue
                ei = calc_ei(number(prop["Ec"], "Ec"), number(prop.get(inertia, prop.get("I")), inertia),
                             number(factor.get("Bd"), "Bd", nonnegative=True))
                k, lu = direction_properties(prop, axis)
                pc = calc_pc(ei, k, lu)
                delta = calc_delta(cm_value, pu, pc)
                result.update({f"EI_{direction}": ei, f"Pc_{direction}": pc,
                               f"Delta_{direction}": 1.0 if order.get("Ignorar_2do_Orden") == "Si" else delta})
        except DesignFailure as exc:
            result.update(failure(exc))
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            result.update(pending(exc))
        results.append(result)
    return results
