"""Completar propiedades importadas preservando valores del modelo y registrando adopciones manuales."""
from copy import deepcopy
from collections import Counter
from axis.columnas.validation import key, number, property_state
from axis.core.database import read_csv, read_json
from axis.data.column_project import encode_csv, encode_json, publish


PROPERTY_FIELDS = {"k", "lu", "k2", "k3", "lu2", "lu3", "Ix", "Iy", "Ag", "Ec", "Bd", "fc", "fy", "h2", "h3"}


def merge_imported_properties(snapshot, existing, previous, bd=None):
    """ETABS es la fuente de la nueva geometría/materiales; Bd se adopta explícitamente."""
    tables, metadata = snapshot["tables"], snapshot["metadata"]
    if "col_props" not in tables:
        return
    captured_keys = Counter(key(row) for row in tables["col_props"])
    expected = {key(row) for row in tables["col_esfuerzos"]}
    if expected - set(captured_keys) or any(count != 1 for count in captured_keys.values()):
        raise ValueError("Captura de propiedades incompleta o duplicada; no se modificaron las entradas.")
    old = {key(row): row for row in existing}
    imported = {key(row) for row in tables["col_props"]}
    same_model = bool(metadata.get("model")) and metadata.get("model") == previous.get("model")
    rows = []
    for captured in tables["col_props"]:
        row = dict(captured)
        source = metadata.setdefault("properties", {}).setdefault(row["Story"], {}).setdefault(row["Unique_Name"], {})
        value = bd if bd is not None else old.get(key(row), {}).get("Bd") if same_model else None
        if value is not None and str(value).strip():
            row["Bd"] = number(value, "Bd", nonnegative=True)
            source["Bd"] = {"value": row["Bd"], "source": "usuario: --bd" if bd is not None else "adopción previa, mismo modelo"}
        rows.append(property_state(row))
    tables["col_props"] = rows + [row for row in existing if key(row) not in imported]


def update_properties(project, names, values, story=None):
    """Actualización por campo y grupo, sin obligar a reescribir geometría importada."""
    if not values or set(values) - PROPERTY_FIELDS:
        raise ValueError("Indique propiedades reconocidas para actualizar.")
    values = {name: number(value, name, nonnegative=name == "Bd", positive=name != "Bd") for name, value in values.items()}
    rows = read_csv(project, "col_props")
    selected = None if names == ["--todas"] else {name.strip().upper() for name in names}
    targets = [row for row in rows if (selected is None or key(row)[1] in selected) and (story is None or row["Story"] == story)]
    if not targets or (selected is not None and selected - {key(row)[1] for row in targets}):
        raise ValueError("Hay columnas/pisos sin propiedades importadas; no se modificaron datos.")
    metadata = deepcopy(read_json(project, "col_import.json") or {})
    for row in targets:
        if "k" in values:
            row.update(k2=None, k3=None)
        if "lu" in values:
            row.update(lu2=None, lu3=None)
        row.update(values)
        if "h2" in values or "h3" in values:
            row["Depth_Source"] = "usuario: dimensiones locales en cm"
        if "Bd" in values:
            row["Bd_Mode"] = "manual"
        updated = property_state(row)
        row.clear()
        row.update(updated)
        source = metadata.setdefault("properties", {}).setdefault(row["Story"], {}).setdefault(row["Unique_Name"], {})
        overrides = source.setdefault("manual_overrides", {})
        for common in ("k", "lu"):
            if common in values:
                for axis in (2, 3):
                    overrides.pop(f"{common}{axis}", None)
        overrides.update(values)
    publish(project, {"elements/col_props.csv": encode_csv(rows), "elements/col_import.json": encode_json(metadata)})
    return len(targets)
