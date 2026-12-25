"""Importación completa antes de persistir; las capturas fallidas conservan el proyecto anterior."""
from axis.data.column_capture import capture_columns
from axis.data.column_project import encode_csv, encode_json, publish
from axis.columnas.validation import key, number
from axis.application.column_properties import merge_imported_properties
from axis.core.database import read_csv, read_json
from axis.application.column_bd import attach_bd, bd_options


def import_columns(project, r_x=8, r_y=8, combinations=None, *, capture=None, bd=None, live_fraction=None,
                   case_fractions=None, include_shear=False):
    rx, ry = number(r_x, "R_X", positive=True), number(r_y, "R_Y", positive=True)
    if min(rx, ry) < 1:
        raise ValueError("R debe ser no menor que uno.")
    saved_bd = read_json(project, "col_bd.json") or {}
    include_shear = include_shear or bool(read_json(project, "col_cortante.json"))
    option = bd_options(saved_bd, bd, live_fraction, case_fractions)
    if capture is None:
        extra = {"include_shear": True} if include_shear else {}
        snapshot = capture_columns(combinations, bd_policy=option.get("policy"), **extra)
    else:
        snapshot = capture(combinations)
    if option["mode"] == "manual":
        snapshot["bd"] = option
        snapshot["tables"]["col_casos_bd"] = []
    required = ("col_esfuerzos", "col_story_forces", "col_drifts", "col_alturas")
    tables = snapshot["tables"]
    if any(not tables.get(name) for name in required):
        raise ValueError("Captura incompleta; no se modificaron las tablas guardadas.")
    if "col_props" in tables:
        old_props, old_import = read_csv(project, "col_props"), read_json(project, "col_import.json") or {}
        merge_imported_properties(snapshot, old_props, old_import, option.get("value"))
        attach_bd(snapshot, old_props, old_import, reset=bd == "auto")
        if option["mode"] == "manual":
            captured = {key(row) for row in tables["col_esfuerzos"]}
            for row in tables["col_props"]:
                if key(row) in captured:
                    row["Bd_Mode"] = "manual"
    context = snapshot.get("bd", {})
    if context:
        context["model"] = snapshot["metadata"].get("model")
        changed_model = saved_bd.get("model") and saved_bd["model"] != context["model"]
        reused_live = live_fraction is None and saved_bd.get("policy", {}).get("live_fraction") is not None
        reused_cases = case_fractions is None and saved_bd.get("policy", {}).get("case_fractions")
        if context.get("mode") == "automatic" and changed_model and (reused_live or reused_cases):
            context["error"] = "Criterio de duración de otro modelo; declare --fraccion-viva y --fraccion-caso para el modelo actual."
    tables = dict(tables, col_factor_r=[{"R_X": rx, "R_Y": ry}])
    files = {f"elements/{name}.csv": encode_csv(rows) for name, rows in tables.items()}
    files["elements/col_ejes.json"] = encode_json(snapshot["frames"])
    files["elements/col_import.json"] = encode_json(snapshot["metadata"])
    if snapshot.get("bd"):
        files["elements/col_bd.json"] = encode_json(snapshot["bd"])
    if snapshot.get("shear_capture"):
        snapshot["shear_capture"]["model"] = snapshot["metadata"].get("model")
        files["elements/col_cortante_captura.json"] = encode_json(snapshot["shear_capture"])
    elif read_json(project, "col_cortante_captura.json"):
        files["elements/col_cortante_captura.json"] = encode_json({"error": "Reimporte con --cortante para actualizar la captura."})
    publish(project, files)
    return {name: len(rows) for name, rows in tables.items()}
