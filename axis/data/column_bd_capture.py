"""Definiciones y esfuerzos de casos para Bd; captura adicional coherente, sin crear casos de ETABS."""
from axis.columnas.load_combinations import bd_policy_signature, expand_combination, validate_bd_policy
from axis.columnas.validation import number
from axis.data.column_property_factors import api_values
from axis.data.column_tables import column_forces


def csi_array(result, label):
    values = api_values(result, label, 4)
    count = int(values[0])
    arrays = [list(value or []) for value in values[1:4]]
    if count <= 0 or any(len(value) != count for value in arrays):
        raise ValueError(f"Catálogo incompleto: {label}")
    return list(zip(*arrays))


def read_case(sap, name, policy):
    result = {"fraction": None, "loads": []}
    try:
        kind = int(api_values(sap.LoadCases.GetTypeOAPI(name), "LoadCases.GetTypeOAPI")[0])
        result["type"] = kind
        override = policy["case_fractions"].get(name)
        if kind == 4:
            if override not in (None, 0):
                raise ValueError("Un caso espectral no proporciona una carga sostenida estática firmada.")
            result["fraction"] = 0
            result["criterion"] = "ResponseSpectrum: no sostenido"
            return result
        if kind != 1:
            raise ValueError("Tipo de caso sin descomposición estática lineal compatible con Bd automático.")
        initial = api_values(sap.LoadCases.StaticLinear.GetInitialCase(name), "StaticLinear.GetInitialCase")[0]
        if str(initial or "").strip().casefold() not in ("", "none", "zero"):
            raise ValueError("Caso con condición inicial; no se presupone qué parte de esa respuesta es sostenida.")
        values = csi_array(sap.LoadCases.StaticLinear.GetLoads(name), "StaticLinear.GetLoads")
        fractions = set()
        for load_type, pattern, factor in values:
            factor = number(factor, "Factor del caso")
            if factor == 0:
                continue
            if load_type == "Accel":
                load_fraction, pattern_type = 0, None
            elif load_type == "Load":
                pattern_type = int(api_values(sap.LoadPatterns.GetLoadType(pattern), "LoadPatterns.GetLoadType")[0])
                if pattern_type in (1, 2):
                    load_fraction = 1
                elif pattern_type in (3, 4, 11, 13):
                    load_fraction = policy["live_fraction"]
                elif pattern_type in (5, 6):
                    load_fraction = 0
                else:
                    load_fraction = None
            else:
                raise ValueError(f"Componente de caso no reconocido: {load_type}")
            result["loads"].append(dict(type=load_type, name=pattern, factor=factor, pattern_type=pattern_type,
                                        sustained_fraction=load_fraction))
            fractions.add(load_fraction)
        if override is not None:
            result.update(fraction=override, criterion="fracción de caso adoptada explícitamente por el usuario")
        elif None in fractions:
            raise ValueError("Declare --fraccion-viva o --fraccion-caso para las cargas cuya duración no está definida.")
        elif len(fractions) != 1:
            raise ValueError("Caso con componentes de distinta duración: se requieren casos separados o criterio explícito por caso.")
        else:
            result.update(fraction=fractions.pop(), criterion="tipos de patrón CSI y fracción viva declarada")
    except Exception as exc:
        result["error"] = str(exc)
    return result


def capture_bd(sap, combinations, policy, reader, force_unit, length_unit):
    policy = validate_bd_policy(policy)
    result = {"mode": "automatic", "policy": policy, "combinations": {}, "cases": {}, "issues": []}
    result["policy_signature"] = bd_policy_signature(policy)

    def combination(name, path=()):
        if name in result["combinations"]:
            return
        if len(path) >= 100:
            raise ValueError("Anidamiento excesivo de combinaciones.")
        definition = result["combinations"][name] = {}
        try:
            definition["type"] = int(api_values(sap.RespCombo.GetTypeCombo(name), "RespCombo.GetTypeCombo")[0])
            members = csi_array(sap.RespCombo.GetCaseList(name), "RespCombo.GetCaseList")
            definition["members"] = [dict(kind=int(kind), name=child, factor=number(factor, "Factor de combinación"))
                                     for kind, child, factor in members]
            for member in definition["members"]:
                if member["factor"] == 0:
                    continue
                if member["kind"] == 1:
                    combination(member["name"], (*path, name))
                elif member["kind"] == 0 and member["name"] not in result["cases"]:
                    result["cases"][member["name"]] = read_case(sap, member["name"], policy)
        except Exception as exc:
            definition["error"] = str(exc)

    for name in combinations:
        combination(name)
        try:
            expand_combination(name, result["combinations"])
        except ValueError as exc:
            result["issues"].append(str(exc))
    cases = sorted(name for name, definition in result["cases"].items() if definition.get("type") == 1)
    forces = []
    if cases:
        # Las selecciones de tabla se restauran incluso si falla la lectura. Un fallo cancela toda la captura.
        raw, result["selection"] = reader(sap, "Element Forces - Columns", [], cases=cases)
        forces = column_forces(raw, force_unit, length_unit)
    result["captured_cases"] = cases
    return result, forces
