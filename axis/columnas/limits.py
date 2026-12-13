"""Límites de columnas E.060; cm, tf y tf·m, en los ejes locales ETABS."""
import math
from itertools import product

from axis.columnas.validation import number, require_verified


CALCULATION_VERSION = "e060-columns-minimum-moments-1"
SLENDERNESS_LIMIT = 100.0


def minimum_eccentricities(prop, orders, compression):
    """10.12.3.2: e=15+0.03h en mm; h es la dimensión perpendicular al eje de flexión."""
    result = {}
    for component, direction, depth in (("M2", "Y", "h3"), ("M3", "X", "h2")):
        order = orders.get(direction)
        require_verified(order, "Falta comprobar ejes, estabilidad o esbeltez.")
        if not compression or order.get("Ignorar_2do_Orden") == "Si":
            eccentricity = 0.0
        else:
            if order.get("Ignorar_2do_Orden") != "No":
                raise ValueError("Falta determinar si se deben considerar efectos de esbeltez.")
            h = number(prop.get(depth), f"{depth} (cm), necesario para E.060 10.12.3.2", positive=True)
            eccentricity = (1.5 + 0.03 * h) / 100
        result[f"Min_Ecc_{component}_m"] = eccentricity
    return result


def signed_minimum(moment, minimum):
    """Cero no tiene un signo conocido: sus dos sentidos se comprueban como hipótesis."""
    if moment == 0:
        return [-minimum, minimum] if minimum else [0.0]
    return [math.copysign(max(abs(moment), minimum), moment)]


def minimum_design_vectors(vectors, row):
    """Amplía demandas de diseño sin atribuir signos de hipótesis a las filas de ETABS."""
    coefficients = [number(row.get(f"Min_Ecc_{m}_m", 0), m, nonnegative=True) for m in ("M2", "M3")]
    result = []
    for p, m2, m3 in vectors:
        compression = max(0.0, -p)
        alternatives = [signed_minimum(m, compression * e) for m, e in zip((m2, m3), coefficients)]
        result.extend((p, a, b) for a, b in product(*alternatives))
    return list(dict.fromkeys(result))
