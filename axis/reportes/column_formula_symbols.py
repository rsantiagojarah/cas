"""Definiciones y unidades de las expresiones impresas; sin cálculos estructurales."""
import re


SYMBOLS = {
    "Q": "índice de estabilidad del entrepiso [adimensional]",
    "ΣP_u": "suma de cargas axiales de compresión del entrepiso [tf]",
    "V_{us}": "cortante del entrepiso para la condición evaluada [tf]",
    "Δ": "desplazamiento lateral relativo del entrepiso [m]",
    "h_e": "altura del entrepiso [m]",
    "Δ/h_e": "deriva relativa amplificada del entrepiso [adimensional]",
    "r": "radio de giro respecto del eje de flexión [cm]",
    "I_g": "inercia bruta respecto del eje de flexión [cm⁴]",
    "A_g": "área bruta de concreto de la sección [cm²]",
    "λ": "esbeltez de la columna, k·lᵤ/r [adimensional]",
    "k": "factor de longitud efectiva [adimensional]",
    "l_u": "longitud no arriostrada de la columna [cm]",
    "λ_{lim}": "límite para omitir los efectos de segundo orden [adimensional]",
    "C_m": "factor de distribución de momentos [adimensional]",
    "β_d": "fracción de carga axial sostenida [adimensional]",
    "P_{u,sost}": "carga axial de compresión sostenida [tf]",
    "P_{u,total}": "carga axial total de compresión de la misma hipótesis [tf]",
    "EI": "rigidez efectiva a flexión [kgf·cm²]",
    "E_c": "módulo de elasticidad del concreto [kgf/cm²]",
    "P_c": "carga crítica de pandeo respecto del eje evaluado [kgf]",
    "δ": "factor de magnificación de momentos [adimensional]",
    "δ_{adop}": "factor de magnificación adoptado [adimensional]",
    "P_{u,kgf}": "magnitud positiva de la compresión usada en magnificación [kgf]",
    "P_u": "carga axial de la hipótesis de diseño, negativa en compresión [tf]",
    "P": "carga axial de ETABS, negativa en compresión [tf]",
    "P_{ETABS}": "carga axial reportada por ETABS, negativa en compresión [tf]",
    "N": "carga axial representada en las superficies, positiva en compresión [tf]",
    "P_{u,min}": "magnitud positiva de la compresión para el momento mínimo [tf]",
    "h": "dimensión de la sección en la dirección de flexión [m]",
    "h_2": "dimensión de la sección paralela al eje local 2 [cm]",
    "h_3": "dimensión de la sección paralela al eje local 3 [cm]",
    "M_{min}": "momento mínimo antes de magnificar [tf·m]",
    "e_{min}": "excentricidad mínima adoptada [m]",
    "M_2": "momento respecto del eje local 2 [tf·m]",
    "M_3": "momento respecto del eje local 3 [tf·m]",
    "d_2": "desplazamiento del origen de referencia en dirección local +2 [m]",
    "d_3": "desplazamiento del origen de referencia en dirección local +3 [m]",
    "θ": "giro de los ejes ETABS hacia los ejes del detalle CAD [°]",
    "M_{2,c}": "momento M₂ trasladado al origen del detalle [tf·m]",
    "M_{3,c}": "momento M₃ trasladado al origen del detalle [tf·m]",
    "M_{2,CAD}": "momento en el eje +2 del detalle CAD [tf·m]",
    "M_{3,CAD}": "momento en el eje +3 del detalle CAD [tf·m]",
    "η": "utilización radial P–M₂–M₃; cumple cuando η ≤ 1 [adimensional]",
    "t": "factor de escala del vector de demanda hasta la superficie de diseño [adimensional]",
    "ε_{cu}": "deformación última del concreto en compresión [adimensional]",
    "σ_c": "esfuerzo del bloque equivalente de concreto [kgf/cm²]",
    "f’_c": "resistencia especificada del concreto a compresión [kgf/cm²]",
    "a": "profundidad del bloque equivalente de compresión [cm]",
    "β_1": "factor de profundidad del bloque de Whitney [adimensional]",
    "c": "profundidad del eje neutro desde la fibra extrema comprimida [cm]",
    "f_s": "esfuerzo normal en la barra longitudinal [kgf/cm²]",
    "E_s": "módulo de elasticidad del acero [kgf/cm²]",
    "ε_s": "deformación longitudinal de la barra [adimensional]",
    "f_y": "esfuerzo de fluencia del acero longitudinal [kgf/cm²]",
    "F": "fuerza normal de cada contribución de concreto o acero [kgf]",
    "x": "coordenada paralela a +2 CAD, desde el centroide de concreto [cm]",
    "y": "coordenada paralela a +3 CAD, desde el centroide de concreto [cm]",
    "φ": "factor de reducción de resistencia de la E.060 [adimensional]",
    "P_n": "resistencia axial nominal de compresión, positiva en esta expresión [kgf]",
    "P_b": "fuerza axial nominal del estado balanceado [kgf]",
    "L": "fuerza de transición usada para obtener φ [kgf]",
    "P_0": "resistencia axial nominal de compresión pura [tf]",
    "A_s": "área total de acero longitudinal [cm²]",
}


def entries(*symbols):
    display = {"P_{u,kgf}": "P_u", "P_{u,min}": "P_u"}
    return [(display.get(symbol, symbol), SYMBOLS[symbol]) for symbol in symbols]


def legend_definitions(expression, label=""):
    """La familia conserva unidades y distingue momentos de extremo de ejes locales."""
    raw = str(expression)
    text = re.sub(r"[\s_{}]", "", raw).lower()
    lhs = re.split(r"[=≤≥<>]", text, maxsplit=1)[0]
    if "petabs" in text and "n=" in text:
        return entries("P_{ETABS}", "N")
    if "magnificaciónx=m3" in text:
        return entries("M_2", "M_3")
    if "σc=" in text:
        return entries("σ_c", "f’_c", "a", "β_1", "c")
    if "εcu=" in text:
        return entries("ε_{cu}")
    if "fs=" in text:
        return entries("f_s", "E_s", "ε_s", "f_y")
    if "p0=" in text:
        return entries("P_0", "f’_c", "A_g", "A_s", "f_y", "φ")
    if "φ" in text:
        return entries("φ", "P_n", "P_b", "L", "f’_c", "A_g") if "l=" in text else entries("φ")
    if "σ" in raw or "ε" in raw:
        return []
    if lhs.startswith("q"):
        return entries("Q", "ΣP_u", "V_{us}", "Δ", "h_e") if "vus·he" in text else entries("Q", "ΣP_u", "V_{us}", "Δ/h_e")
    if lhs.startswith("r") or ("√" in text and label.startswith("r ")):
        return entries("r", "I_g", "A_g")
    if "min[34" in text or label.startswith("Límite para omitir"):
        terms = entries("λ", "k", "l_u", "r") if "klu/r" in text else entries("λ_{lim}")
        return terms + end_moments()
    if lhs.startswith("λ") or "klu/r" in text:
        return entries("λ", "k", "l_u", "r")
    if lhs.startswith("βd") or label.startswith("βd"):
        return entries("β_d", "P_{u,sost}", "P_{u,total}")
    if lhs.startswith("ei"):
        return entries("EI", "E_c", "I_g", "β_d") if "/" in raw else entries("EI")
    if lhs.startswith("pc"):
        return entries("P_c", "EI", "k", "l_u") if "/" in raw else entries("P_c")
    if lhs.startswith("cm") or label.startswith("Cm"):
        return entries("C_m") + (end_moments() if "max" in text else [])
    if lhs.startswith("δ"):
        return entries("δ_{adop}") if "adop" in lhs else entries("δ", "C_m", "P_{u,kgf}", "P_c")
    if lhs.startswith("mmín") or lhs.startswith("mmin"):
        if "max(0" in text:
            return entries("M_{min}", "P", "e_{min}", "δ")
        return entries("M_{min}", "P_{u,min}", "h")
    if lhs.startswith("emin"):
        return entries("e_{min}")
    if lhs in ("h2", "h3"):
        return entries("h_2" if lhs == "h2" else "h_3")
    if lhs.startswith(("m2cad", "m3cad")):
        return entries("M_{2,CAD}", "M_{3,CAD}", "M_{2,c}", "M_{3,c}", "θ")
    if lhs.startswith(("m2c", "m3c")):
        return entries("M_{2,c}", "M_{3,c}", "M_2", "M_3", "P", "d_2", "d_3")
    if "Σ" in raw:
        return entries("P", "M_2", "M_3", "F", "x", "y")
    if lhs.startswith("t") or lhs.startswith("η"):
        return entries("η", "t") if "t" in text or "/" in text else entries("η")
    if "η" in text or "tpu" in text:
        return entries("P_u", "M_2", "M_3", "η", "t")
    if lhs == "p":
        return entries("P")
    return []


def end_moments():
    return [("M_1", "momento de menor magnitud en los extremos, con el signo de curvatura [tf·m]"),
            ("M_2", "momento de mayor magnitud en los extremos, del mismo plano de flexión [tf·m]")]
