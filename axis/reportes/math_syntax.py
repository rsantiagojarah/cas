"""Sintaxis de presentación matemática; no evalúa expresiones ni modifica resultados."""
import math
import re


def split_top(expression, operators, *, last=False):
    depth, found = 0, None
    for index, char in enumerate(expression):
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        if depth or char not in operators or not index:
            continue
        left, right = expression[:index].strip(), expression[index + 1:].strip()
        if not left or not right:
            continue
        if char in "+−" and expression[index - 1] in "·/=+−":
            continue
        if char == "/" and re.search(r"(?:kgf|kg|cm|mm|tf|m)$", left) and re.match(r"(?:cm|mm|m|s)(?:\^|\b)", right):
            continue
        found = (left, char, right)
        if not last:
            break
    return found


def whole_group(expression):
    if not expression or expression[0] not in "([{":
        return False
    end = {"(": ")", "[": "]", "{": "}"}[expression[0]]
    depth = 0
    for i, char in enumerate(expression):
        if char == expression[0]:
            depth += 1
        elif char == end:
            depth -= 1
        if depth == 0:
            return i == len(expression) - 1
    return False


def mathematical_text(expression):
    """Acorta únicamente la precisión impresa y normaliza los símbolos técnicos."""
    expression = str(expression).replace("βd", "β_d").replace("ΣPu", "ΣP_u")
    expression = expression.replace("Mmín,M2", "M_{min,2}").replace("Mmín,M3", "M_{min,3}")
    for old, new in (("Pu,sost", "P_{u,sost}"), ("Pu,total", "P_{u,total}"), ("0.4EcIg", "0.4·E_c·I_g"),
                     ("klu", "k·l_u"), ("tPu", "t·P_u"), ("tM2", "t·M_2"), ("tM3", "t·M_3")):
        expression = expression.replace(old, new)
    symbols = {"M2CAD": "M_{2,CAD}", "M3CAD": "M_{3,CAD}", "M2c": "M_{2,c}", "M3c": "M_{3,c}",
               "Pu": "P_u", "Pc": "P_c", "Cm": "C_m", "Mmín": "M_min", "h2": "h_2", "h3": "h_3",
               "M1": "M_1", "M2": "M_2", "M3": "M_3", "P0": "P_0", "Pn": "P_n", "Pb": "P_b", "Nmax": "N_{max,d}",
               "f’c": "f’_c", "f'c": "f’_c", "Ag": "A_g", "As": "A_s", "Ig": "I_g", "Ec": "E_c",
               "fy": "f_y", "fs": "f_s", "Es": "E_s", "εcu": "ε_{cu}", "εs": "ε_s", "σc": "σ_c", "β1": "β_1"}
    for old, new in symbols.items():
        expression = re.sub(r"(?<![A-Za-z_])" + old + r"(?![A-Za-z_])", new, expression)

    def compact(match):
        value = float(match[0])
        if not math.isfinite(value):
            return match[0]
        if value and (abs(value) >= 1e7 or abs(value) < 1e-4):
            mantissa, exponent = f"{value:.4e}".split("e")
            return mantissa.rstrip("0").rstrip(".") + "·10^{" + str(int(exponent)) + "}"
        if value != round(value) and round(value, 4) == round(value):
            return repr(value)
        if 0 < abs(value) < .1:
            return f"{value:.6g}"
        return f"{value:.4f}".rstrip("0").rstrip(".")

    expression = re.sub(r"(?<![\w.])\d+(?:\.\d+)?(?:[eE][+-]?\d+)?(?![\w.])", compact, expression)
    expression = expression.replace("cosθ", "cos(θ)").replace("sinθ", "sin(θ)").replace("*", "·")
    expression = expression.replace("0.75P_c", "0.75·P_c")
    expression = re.sub(r"(\d)(?=\()", r"\1·", expression)
    return expression.replace("×", "·").replace("-", "−").replace("²", "^2").replace("³", "^3").replace("⁴", "^4")
