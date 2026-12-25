"""Esbeltez local y clasificación obtenida de las direcciones globales efectivamente presentes."""
import math
from axis.columnas.axes import global_directions
from axis.columnas.validation import direction_properties, key, number, pending, validate_properties
from axis.columnas.validation import failure
from axis.columnas.limits import SLENDERNESS_LIMIT


def compute_second_order(esbeltez, props, q_results, frames=None, esfuerzos=None):
    props_map = {key(p): p for p in props}
    q_map = {(r["Story"], r["Direction"]): r for r in q_results}
    compressed = None if esfuerzos is None else set()
    for force in esfuerzos or []:
        try:
            if number(force.get("P"), "P") < 0:
                compressed.add(key(force))
        except (ValueError, TypeError):
            pass  # La demanda inválida conserva su estado pendiente en las etapas posteriores.
    results = []
    for row in esbeltez:
        prop = props_map.get(key(row))
        for direction, inertia in (("X", "Iy"), ("Y", "Ix")):
            result = {"Story": row["Story"], "Unique_Name": row["Unique_Name"], "Direction": direction,
                      "Arriostrado": "", "k": None, "I": None, "r": None, "lu": None, "M1/M2": None,
                      "34-12(M1/M2)": None, "(k*lu)/r": None, "Ignorar_2do_Orden": "SV",
                      "Estado": "VERIFICADO", "Motivo": ""}
            try:
                if prop is None:
                    raise ValueError("Faltan propiedades de la columna/piso.")
                validate_properties(prop)
                if row.get("Estado") == "SIN VERIFICAR":
                    raise ValueError(row.get("Motivo", "Momentos extremos pendientes."))
                involved = global_directions((frames or {}).get(str(row["Unique_Name"])), direction)
                global_rows = [q_map.get((row["Story"], d)) for d in involved]
                if not global_rows or any(r is None or r.get("Estado") == "SIN VERIFICAR" for r in global_rows):
                    raise ValueError("Falta estabilidad Q para las direcciones globales que participan.")
                braced = all(r["Classification"] == "Arriostrado" for r in global_rows)
                k, lu = direction_properties(prop, 3 if direction == "X" else 2)
                area = number(prop["Ag"], "Ag", positive=True)
                value_i = number(prop.get(inertia, prop.get("I")), inertia, positive=True)
                radius = math.sqrt(value_i / area)
                slender = k * lu / radius
                m1, m2 = (number(row.get(f"M{n}_{direction}"), f"M{n}") for n in (1, 2))
                ratio = m1 / m2 if abs(m2) > 1e-10 else 1.0
                limit = min(34 - 12 * ratio, 40)
                result.update(Arriostrado="Si" if braced else "No", k=k, I=value_i, r=radius, lu=lu,
                              **{"M1/M2": ratio, "34-12(M1/M2)": limit, "(k*lu)/r": slender},
                              Ignorar_2do_Orden="Si" if (slender <= limit if braced else slender < 22) else "No")
                if slender > SLENDERNESS_LIMIT and (compressed is None or key(row) in compressed):
                    result.update(failure(f"E.060 10.11.5: klu/r={slender:.6g} > 100 en flexión local {direction}."))
            except (ValueError, TypeError, KeyError) as exc:
                result.update(pending(exc))
            results.append(result)
    return results
