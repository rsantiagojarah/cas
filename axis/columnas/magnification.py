"""Una sola fuente para EI, carga crítica y magnificación local de columnas."""
import math
from axis.columnas.validation import number


def calc_ei(ec, ig, bd):
    number(ec, "Ec", positive=True)
    number(ig, "I", positive=True)
    number(bd, "Bd", nonnegative=True)
    return number(0.4 * ec * ig / (1 + bd), "EI", positive=True)


def calc_pc(ei, k, lu):
    for value, name in ((ei, "EI"), (k, "k"), (lu, "lu")):
        number(value, name, positive=True)
    return number(math.pi ** 2 * ei / (k * lu) ** 2, "Pc", positive=True)


def calc_delta(cm, pu, pc):
    number(cm, "Cm", positive=True)
    number(pu, "Pu compresión", nonnegative=True)
    number(pc, "Pc", positive=True)
    denominator = 1 - pu / (0.75 * pc)
    if denominator <= 0:
        raise ValueError("Pu ≥ 0.75 Pc: magnificación fuera del dominio del método.")
    return max(1.0, cm / denominator)
