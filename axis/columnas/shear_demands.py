"""Cortantes firmados y componente sísmica ampliada: nunca multiplica la gravedad por 2,5."""
import math
from axis.columnas.axes import diagram_force, global_directions
from axis.columnas.load_combinations import expand_combination
from axis.columnas.validation import key, number
from axis.interaction import InteractionSurface, transform_demand


def local_rule(config, frame, axis):
    directions = global_directions(frame, "X" if axis == 2 else "Y")
    systems = {config["systems"][direction] for direction in directions}
    from axis.columnas.shear_config import SYSTEMS

    rules = {SYSTEMS[system] for system in systems}
    if len(rules) != 1:
        raise ValueError("El eje local proyecta sobre sistemas distintos; requiere evaluación acoplada por dirección.")
    return rules.pop(), "/".join(sorted(systems)), "/".join(directions)


def nominal_local_surface(points, assignment):
    diagram_force(assignment, 0, 0, 0)  # Misma confirmación pública de ejes/origen que P–M.
    angle = number(assignment.get("Giro"), "Giro")
    d2, d3 = number(assignment.get("Origen2"), "Origen2"), number(assignment.get("Origen3"), "Origen3")
    transformed = []
    for point in points:
        p, m2, m3 = transform_demand(float(point["p"]), float(point["m2"]), float(point["m3"]), -angle)
        transformed.append(dict(point, p=p, m2=m2+d3*p, m3=m3-d2*p))
    return InteractionSurface(transformed)


def amplified_shear(row, component, context, base_rows):
    terms = expand_combination(str(row.get("Output_Case", "")), context.get("combinations", {}))
    gravity, seismic, dynamic = 0.0, 0.0, False
    for name, factor in terms.items():
        definition = context.get("cases", {}).get(name, {})
        if definition.get("error") or type(definition.get("seismic")) is not bool:
            raise ValueError(f"Clasificación sísmica no disponible: {name}.")
        if definition.get("type") == 4 and definition["seismic"]:
            dynamic = True
            continue
        if definition.get("type") != 1:
            raise ValueError(f"Caso no compatible con ampliación lineal: {name}.")
        matches = [case for case in base_rows if key(case) == key(row) and case.get("Output_Case") == name
                   and math.isclose(float(case["Station"]), float(row["Station"]), abs_tol=1e-7)]
        if len(matches) != 1 or str(matches[0].get("Step_Type", "")).upper() not in ("", "NONE"):
            raise ValueError(f"Sin contribución estática única de {name} en la misma estación.")
        value = factor * number(matches[0].get(component), component)
        if definition["seismic"]:
            seismic += value
        else:
            gravity += value
    total = number(row.get(component), component)
    if dynamic:
        if str(row.get("Step_Type", "")).upper() not in ("MAX", "MIN"):
            raise ValueError("La ampliación espectral requiere las envolventes Max/Min de ETABS.")
        seismic = total - gravity
    elif not math.isclose(gravity+seismic, total, rel_tol=1e-5, abs_tol=1e-4):
        raise ValueError("Los casos base no reproducen el cortante importado.")
    return dict(value=gravity+2.5*seismic, gravity=gravity, seismic=seismic)


def design_demand(rows, axis, rule, geometry, surface, context, base_rows):
    component = f"V{axis}"
    values = [number(row.get(component), component) for row in rows]
    source = rows[max(range(len(rows)), key=lambda index: abs(values[index]))]
    analysis = max(abs(value) for value in values)
    result = dict(Vu_Analysis=analysis, Analysis_Case=source.get("Output_Case"), Analysis_Step=source.get("Step_Type", ""),
                  Analysis_Station=source.get("Station"), Analysis_Signed=number(source[component], component),
                  Rule=rule, Vu_Design=analysis, V25=None, Vcap=None, Capacity_States=[], Amplified_Cases=[],
                  Demand_Basis="11: cortante amplificado del análisis")
    if rule == "11":
        return result
    pressure = [number(row.get("P"), "P") for row in rows]
    stations = [number(row.get("Station"), "Station", nonnegative=True) for row in rows]
    if max(stations)-min(stations) < geometry["clear_height_cm"] / 100 - 1e-5:
        raise ValueError("Las estaciones importadas no cubren la altura libre de la columna.")
    angle = 0 if axis == 2 else 90  # V2–M3; V3–M2, en ejes ETABS.
    capacities = [surface.moment_component_range(min(pressure), max(pressure), angle+sign) for sign in (0, 180)]
    factor = 1.25 if rule == "21.6" else 1
    gravity = number(geometry.get(f"gravity_shear{axis}_tf", 0), "Cortante isostático gravitatorio", nonnegative=True)
    capacity = factor * sum(record["moment"] for record in capacities) / (geometry["clear_height_cm"] / 100) + gravity
    result.update(P_Low=min(pressure), P_High=max(pressure), Capacity_States=capacities,
                  Vcap=capacity, Capacity_Factor=factor, Gravity_Isostatic=gravity,
                  Demand_Basis=f"{rule}: capacidad en ambos sentidos")
    selected = capacity
    if rule == "21.4":
        try:
            amplified = [dict(amplified_shear(row, component, context, base_rows),
                              case=row.get("Output_Case"), step=row.get("Step_Type"), station=row.get("Station")) for row in rows]
            result.update(V25=max(abs(row["value"]) for row in amplified), Amplified_Cases=amplified)
            selected = min(capacity, result["V25"])
            result["Demand_Basis"] = "21.4.3: menor entre capacidad y sismo ×2,5"
        except (ValueError, TypeError, KeyError) as exc:
            # Diseñar para (a) satisface Vu≥min(a,b); no inventa una reducción por (b).
            result["Amplification_Unavailable"] = str(exc)
            result["Demand_Basis"] = "21.4.3(a): capacidad completa sin reducción por (b)"
    result["Vu_Design"] = max(analysis, selected)
    return result
