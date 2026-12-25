"""Selecciona el criterio persistente de Bd y conserva adopciones manuales explícitas compatibles."""
from copy import deepcopy
from axis.columnas.load_combinations import validate_bd_policy
from axis.columnas.validation import key, number, property_state


def bd_options(previous, bd=None, live_fraction=None, case_fractions=None):
    automatic = bd is None or bd == "auto"
    if not automatic:
        if live_fraction is not None or case_fractions is not None:
            raise ValueError("Seleccione Bd adoptado o fracciones para cálculo automático, sin mezclarlos.")
        return {"mode": "manual", "value": number(bd, "Bd", nonnegative=True)}
    saved = previous.get("policy", {}) if previous.get("mode") == "automatic" else {}
    policy = validate_bd_policy({"live_fraction": saved.get("live_fraction") if live_fraction is None else live_fraction,
                                 "case_fractions": saved.get("case_fractions", {}) if case_fractions is None else case_fractions})
    return {"mode": "automatic", "policy": policy}


def attach_bd(snapshot, existing, previous_import, *, reset=False):
    context = snapshot.get("bd")
    if not context:
        return
    context["model"] = snapshot["metadata"].get("model")
    if context.get("mode") != "automatic":
        return
    old = {key(row): row for row in existing}
    captured_keys = {key(row) for row in snapshot["tables"].get("col_esfuerzos", [])}
    same_model = bool(context["model"]) and context["model"] == previous_import.get("model")
    rows = []
    for captured in snapshot["tables"].get("col_props", []):
        if key(captured) not in captured_keys:
            rows.append(captured)
            continue
        row = dict(captured, Bd_Mode="automatic", Bd=None)
        adopted = old.get(key(row), {}) if same_model and not reset else {}
        value = adopted.get("Bd")
        if adopted.get("Bd_Mode") != "automatic" and value is not None and str(value).strip():
            row.update(Bd_Mode="manual", Bd=number(adopted["Bd"], "Bd adoptado previamente", nonnegative=True))
        source = snapshot["metadata"].setdefault("properties", {}).setdefault(row["Story"], {}).setdefault(row["Unique_Name"], {})
        source["Bd"] = {"mode": row["Bd_Mode"], "value": row["Bd"],
                        "source": "por demanda desde casos ETABS" if row["Bd_Mode"] == "automatic" else "adopción previa conservada"}
        rows.append(property_state(row))
    snapshot["tables"]["col_props"] = rows
    snapshot["metadata"]["bd_policy"] = deepcopy(context.get("policy", {}))
