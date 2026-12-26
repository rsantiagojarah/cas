"""Escritura y contraste de casos/combinaciones propios; nunca reemplaza definiciones ajenas."""

from axis.data.csi_api import arrays, checked, names, values


def write_patterns(sap, plan):
    existing = set(names(sap.LoadPatterns.GetNameList(), "patrones"))
    for name in plan["patterns"]:
        if name not in existing:
            checked(sap.LoadPatterns.Add(name, 5, 0.0, False), f"crear patrón {name}")
        elif values(sap.LoadPatterns.GetLoadType(name), name)[0] != 5:
            raise ValueError(f"Tipo incompatible del patrón {name}.")


def definition_state(sap, patterns, combinations):
    cases, combos = {}, {}
    existing_cases = set(names(sap.LoadCases.GetNameList(), "casos"))
    existing_combos = set(names(sap.RespCombo.GetNameList(), "combinaciones"))
    for name in sorted(patterns):
        if name not in existing_cases:
            raise ValueError(f"Falta el caso generado {name}.")
        cases[name] = dict(type=values(sap.LoadCases.GetTypeOAPI(name), name)[0],
                           initial=values(sap.LoadCases.StaticLinear.GetInitialCase(name), name)[0],
                           loads=sorted(arrays(sap.LoadCases.StaticLinear.GetLoads(name), name)))
    for name in sorted(combinations):
        if name not in existing_combos:
            raise ValueError(f"Falta la combinación generada {name}.")
        combos[name] = dict(type=values(sap.RespCombo.GetTypeCombo(name), name)[0],
                           members=sorted(arrays(sap.RespCombo.GetCaseList(name), name)))
    return dict(cases=cases, combinations=combos)


def write_cases(sap, plan):
    cases = set(names(sap.LoadCases.GetNameList(), "casos"))
    combinations = set(names(sap.RespCombo.GetNameList(), "combinaciones"))
    for name in plan["patterns"]:
        if name in cases and values(sap.LoadCases.GetTypeOAPI(name), name)[0] != 1:
            raise ValueError(f"Tipo incompatible del caso {name}.")
        checked(sap.LoadCases.StaticLinear.SetCase(name), f"crear caso {name}")
        checked(sap.LoadCases.StaticLinear.SetLoads(name, 1, ["Load"], [name], [1.0]), f"cargas de {name}")
    for name, definition in plan["combinations"].items():
        if name in combinations:
            if values(sap.RespCombo.GetTypeCombo(name), name)[0] != 0:
                raise ValueError(f"Tipo incompatible de la combinación {name}.")
            for kind, child, _ in arrays(sap.RespCombo.GetCaseList(name), name):
                checked(sap.RespCombo.DeleteCase(name, kind, child), f"actualizar {name}")
        else:
            checked(sap.RespCombo.Add(name, 0), f"crear {name}")
        for member in definition["members"]:
            checked(sap.RespCombo.SetCaseList(name, member["kind"], member["name"], member["factor"]), f"miembros de {name}")
    actual = definition_state(sap, plan["patterns"], plan["combinations"])
    for name in plan["patterns"]:
        case = actual["cases"][name]
        if case["type"] != 1 or case["loads"] != [("Load", name, 1.0)] or str(case["initial"] or "").casefold() not in ("", "none"):
            raise ValueError(f"No se confirmó la definición estática lineal de {name}.")
    for name, definition in plan["combinations"].items():
        expected = sorted((member["kind"], member["name"], member["factor"]) for member in definition["members"])
        if actual["combinations"][name] != dict(type=0, members=expected):
            raise ValueError(f"No se confirmaron los miembros de {name}.")
    return actual
