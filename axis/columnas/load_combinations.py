"""Expansión firmada de combinaciones lineales; sin inferir componentes por sus nombres."""
from axis.columnas.validation import number
import hashlib


def expand_combination(name, combinations, path=()):
    if name in path or len(path) >= 100:
        raise ValueError("Combinación cíclica o anidamiento excesivo: " + " -> ".join((*path, name)))
    definition = combinations.get(name)
    if not definition or definition.get("error"):
        raise ValueError((definition or {}).get("error", f"Sin definición de combinación: {name}"))
    if definition.get("type") != 0:
        raise ValueError(f"{name}: Bd requiere combinaciones LinearAdd; seleccione las subcombinaciones lineales.")
    members = definition.get("members", [])
    if not members:
        raise ValueError(f"Combinación vacía: {name}")
    terms = {}
    for member in members:
        factor = number(member.get("factor"), "Factor de combinación")
        if factor == 0:
            continue
        child = member.get("name")
        if not isinstance(child, str) or not child:
            raise ValueError("Referencia de carga vacía.")
        if member.get("kind") == 0:
            nested = {child: 1}
        elif member.get("kind") == 1:
            nested = expand_combination(child, combinations, (*path, name))
        else:
            raise ValueError(f"Tipo de referencia CSI desconocido en {name}.")
        for case, coefficient in nested.items():
            terms[case] = number(terms.get(case, 0) + factor * coefficient, "Coeficiente expandido")
    return {case: factor for case, factor in terms.items() if factor != 0}


def validate_bd_policy(policy):
    result = {"live_fraction": policy.get("live_fraction"), "case_fractions": dict(policy.get("case_fractions", {}))}
    if result["live_fraction"] is not None:
        result["live_fraction"] = fraction(result["live_fraction"], "Fracción de carga viva")
    for name, value in result["case_fractions"].items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Nombre de caso vacío en el criterio de cargas sostenidas.")
        result["case_fractions"][name] = fraction(value, f"Fracción sostenida de {name}")
    return result


def fraction(value, label):
    value = number(value, label, nonnegative=True)
    if value > 1:
        raise ValueError(f"{label} debe estar entre 0 y 1.")
    return value


def bd_policy_signature(policy):
    normalized = validate_bd_policy(policy)
    values = (normalized["live_fraction"], tuple(sorted(normalized["case_fractions"].items())))
    return hashlib.sha256(repr(values).encode()).hexdigest()
