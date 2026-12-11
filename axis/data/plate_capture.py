"""Lectura de combinaciones explícitas con restauración de la selección tabular CSI."""

from axis.data.etabs_table_reader import get_table


def selected(database, kind):
    count, names, code = getattr(database, f"GetLoad{kind}SelectedForDisplay")()
    empty = count == 0 and not any(names or [])
    if code != 0 and not (code == 1 and empty):
        raise ValueError(f"No se pudo leer la selección ETABS de {kind}.")
    names = list(names or [])[:count]
    if len(names) != count or any(not isinstance(name, str) or not name for name in names):
        raise ValueError(f"Selección ETABS de {kind} incompleta.")
    return names


def choose(database, kind, names):
    result = getattr(database, f"SetLoad{kind}SelectedForDisplay")(names)
    code = result[-1] if isinstance(result, (tuple, list)) else result
    if code != 0:
        raise ValueError(f"No se pudo establecer la selección ETABS de {kind}.")


def capture_selected_table(sap, table_name, combinations=None, *, cases=None):
    if combinations is None and cases is None:
        return get_table(table_name, log=False, use_cache=False, preserve_units=True), {"mode": "current_display_selection"}
    combinations, cases = list(combinations or []), list(cases or [])
    if not (combinations or cases) or not all(isinstance(name, str) and name.strip() for name in combinations + cases):
        raise ValueError("Declare combinaciones o casos no vacíos para capturar Pier Forces.")
    database = sap.DatabaseTables
    original = {kind: selected(database, kind) for kind in ("Cases", "Combinations")}
    try:
        choose(database, "Cases", cases)
        choose(database, "Combinations", list(combinations))
        if set(selected(database, "Cases")) != set(cases) or set(selected(database, "Combinations")) != set(combinations):
            raise ValueError("ETABS no confirmó la selección de las combinaciones solicitadas.")
        frame = get_table(table_name, log=False, use_cache=False, preserve_units=True)
    finally:
        errors = []
        for kind in ("Combinations", "Cases"):
            try:
                choose(database, kind, original[kind])
                if set(selected(database, kind)) != set(original[kind]):
                    raise ValueError(f"La selección de {kind} no coincide con la original.")
            except Exception as exc:
                errors.append(str(exc))
        if errors:
            raise ValueError("No se pudo restaurar la selección tabular ETABS: " + "; ".join(errors))
    return frame, {"mode": "configured_combinations", "requested": combinations, "requested_cases": cases,
                   "original": original, "restored": True}


def capture_pier_table(sap, combinations=None, *, cases=None):
    return capture_selected_table(sap, "Pier Forces", combinations, cases=cases)
