"""Bd firmado por sección/combinación a partir de las contribuciones sostenidas trazables."""
import math
from axis.columnas.demands import demand_key, station_key
from axis.columnas.load_combinations import bd_policy_signature, expand_combination
from axis.columnas.validation import is_pending, key, number, pending


def compute_bd(esfuerzos, props, context, case_forces):
    properties = {key(prop): prop for prop in props}
    cases = {}
    for row in case_forces:
        cases.setdefault((*key(row), station_key(row), str(row.get("Output_Case", ""))), []).append(row)
    result = []
    for row in esfuerzos:
        record = {name: row.get(name, "") for name in ("Story", "Unique_Name", "Station", "Output_Case", "Step_Type", "Step_Number")}
        record.update(Bd=None, Pu_total_tf=None, Pu_sost_tf=None, P_sost_ETABS_tf=None, Terms=[],
                      Bd_Source="calculado", Estado="VERIFICADO", Motivo="")
        try:
            if is_pending(row):
                raise ValueError(row.get("Motivo", "Demanda pendiente."))
            prop = properties.get(key(row))
            if prop is None:
                raise ValueError("Sin propiedades para la columna/piso.")
            pressure = number(row.get("P"), "P")
            record["Pu_total_tf"] = max(0, -pressure)
            if prop.get("Bd_Mode") != "automatic":
                record.update(Bd=number(prop.get("Bd"), "Bd adoptado", nonnegative=True), Bd_Source="adoptado")
            elif pressure >= 0:
                record.update(Bd_Source="no aplica: sin compresión", Motivo="Bd no interviene en pandeo con P≥0.")
            else:
                record.update(calculate_sustained(row, context, cases))
        except (ValueError, TypeError, KeyError) as exc:
            record.update(pending(exc))
        result.append(record)
    return result


def calculate_sustained(row, context, index):
    if context.get("error"):
        raise ValueError(context["error"])
    if context.get("policy_signature") and context["policy_signature"] != bd_policy_signature(context.get("policy", {})):
        raise ValueError("Cambió el criterio de duración; vuelva a importar los casos con --fraccion-viva/--fraccion-caso.")
    terms = expand_combination(str(row.get("Output_Case", "")), context.get("combinations", {}))
    if not terms:
        raise ValueError("Combinación sin contribuciones para calcular Bd.")
    sustained, total, components, all_static = 0.0, 0.0, [], True
    for case, factor in terms.items():
        definition = context.get("cases", {}).get(case, {})
        if not definition or definition.get("error"):
            raise ValueError(f"{case}: " + definition.get("error", "sin clasificación de duración de cargas"))
        portion = number(definition.get("fraction"), f"Fracción sostenida de {case}", nonnegative=True)
        if portion > 1:
            raise ValueError("Fracción de caso fuera de [0,1].")
        component = dict(case=case, combination_factor=factor, sustained_fraction=portion, P_case_tf=None, P_sost_tf=0)
        if definition.get("type") == 1:
            matches = index.get((*key(row), station_key(row), case), [])
            if len(matches) != 1 or str(matches[0].get("Step_Type", "")).strip().upper() not in ("", "NONE"):
                raise ValueError(f"{case}: sin esfuerzo estático único en la misma columna, piso y estación.")
            pressure = number(matches[0].get("P"), f"P de {case}")
            contribution = number(factor * pressure, "Contribución de caso")
            total = number(total + contribution, "P total reconstruido")
            sustained = number(sustained + portion * contribution, "P sostenida firmada")
            component.update(P_case_tf=pressure, P_sost_tf=portion * contribution)
        elif definition.get("type") == 4 and portion == 0:
            all_static = False  # El P total dinámico se toma de ETABS; no se asigna signo a un espectro.
        else:
            raise ValueError(f"Caso sin respuesta compatible con descomposición sostenida: {case}")
        components.append(component)
    pressure = number(row.get("P"), "P total de ETABS")
    if all_static and not math.isclose(total, pressure, rel_tol=1e-5, abs_tol=1e-4):
        raise ValueError("La suma firmada de casos no reproduce P de la combinación; revise captura y factores.")
    if sustained > 1e-8:
        raise ValueError("La componente sostenida resulta en tracción; Bd de compresión requiere revisión.")
    compression = max(0, -sustained)
    return dict(Bd=number(compression / -pressure, "Bd calculado", nonnegative=True),
                Pu_sost_tf=compression, P_sost_ETABS_tf=sustained, Terms=components)


def bd_index(rows):
    result = {}
    for row in rows:
        identity = demand_key(row)
        if identity in result:
            result[identity] = dict(row, **pending("Demandas duplicadas para asociar Bd y magnificación."))
        else:
            result[identity] = row
    return result
