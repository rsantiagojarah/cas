"""Edición tabular User Loads: esquema CSI inspeccionado antes de modificar el modelo."""

import math

from axis.data.csi_api import checked, names, values
from axis.data.plate_forces import CSI_UNITS, FORCE_TF, LENGTH_M


PATTERNS = "Load Pattern Definitions"
USER_LOADS = "Load Pattern Definitions - Auto Seismic - User Loads"
ALIASES = {
    "name": ("name", "loadpat", "loadpattern"),
    "type": ("type", "loadtype"),
    "is_auto": ("isauto", "isautoload"), "guid": ("guid",),
    "weight": ("selfwtmult", "selfweightmultiplier"),
    "code": ("autoload", "autolateraload", "autolateralload"),
    "story": ("story",), "diaphragm": ("diaph", "diaphragm"),
    "fx": ("fx",), "fy": ("fy",), "mz": ("mz",),
    "at_cm": ("loadat", "apppoint", "loadatcm", "applyatcm", "applytocm", "isloadatcm"),
    "ecc": ("addecc", "addeccen", "addeccratio", "eccratio", "additionaleccentricityratio"),
    "sets": ("numloadsets", "numsets", "numberloadsets", "numberofloadsets", "numbersets"),
    "set": ("loadset", "loadsetno", "loadsetnumber", "set", "setnumber"),
    "x": ("x", "xordinate"), "y": ("y", "yordinate"),
}


def key(value):
    return str(value).replace(" ", "").replace("_", "").replace("?", "").replace("-", "").casefold()


def read_editable(database, table):
    version, count, fields, display_names, _, units, importable = values(database.GetAllFieldsInTable(table), table)
    if count != len(fields) or count != len(display_names) or count != len(importable) or count != len(units):
        raise ValueError(f"Esquema incompleto de {table}.")
    writable = [field for field, flag in zip(fields, importable) if flag]
    mapping = {}
    for field in writable:
        matches = [role for role, aliases in ALIASES.items() if key(field) in aliases]
        if len(matches) != 1 or matches[0] in mapping:
            raise ValueError(f"Esquema CSI no compatible, campo importable {field!r} en {table}; no se modifica ETABS.")
        mapping[matches[0]] = field
    required = {"name", "type", "weight"} if table == PATTERNS else {"name", "story", "diaphragm", "fx", "fy", "mz"}
    if not required.issubset(mapping) or (table == USER_LOADS and not {"at_cm", "ecc", "sets", "set"}.issubset(mapping)):
        raise ValueError(f"Esquema CSI no compatible para {table}; faltan campos obligatorios.")
    raw = database.GetTableForEditingArray(table, "All")
    if not isinstance(raw, (tuple, list)) or len(raw) != 5:
        raise ValueError(f"Respuesta tabular inválida de {table}.")
    edit_version, included, records, flat, code = raw
    included, flat = list(included or []), list(flat or [])
    if code != 0 and not (code == 1 and records == 0 and not flat):
        raise ValueError(f"No se pudo leer {table}: código {code}.")
    if records and (edit_version != version or len(flat) != records * len(included)):
        raise ValueError(f"Versión o filas incompatibles de {table}.")
    rows = [dict(zip(included, flat[start:start + len(included)])) for start in range(0, len(flat), len(included))] if flat else []
    missing = set(writable) - set(included) if records else set()
    at_cm = mapping.get("at_cm")
    ignored = set()
    if missing and at_cm:
        expanded = owned_rows(dict(rows=rows, mapping=mapping), {row.get(mapping["name"]) for row in rows})
        locations = {key(row.get(at_cm, "")) for row in expanded}
        if locations and locations.issubset({"yes", "cm", "true"}):
            ignored = {mapping[role] for role in ("x", "y") if role in mapping}
        elif locations == {"no"} and "ecc" in mapping:
            ignored = {mapping["ecc"]}
    if not missing.issubset(ignored):
        raise ValueError(f"No se pueden preservar todos los campos ajenos de {table}.")
    return dict(key=table, version=version, fields=writable, mapping=mapping, labels=dict(zip(fields, display_names)),
                rows=[{field: row.get(field, "") for field in writable} for row in rows])


def read_tables(sap):
    tables = [read_editable(sap.DatabaseTables, table) for table in (PATTERNS, USER_LOADS)]
    definitions = tables[0]
    field = definitions["mapping"]["name"]
    captured = {row[field] for row in definitions["rows"] if row.get(field)}
    _, version, fields, count, flat = values(sap.DatabaseTables.GetTableForDisplayArray(PATTERNS, GroupName="All"), PATTERNS)
    if version != definitions["version"] or len(flat or []) != count * len(fields or []):
        raise ValueError("Catálogo de patrones incompatible o incompleto.")
    if not {"Name", "IsAuto", "AutoLoad"}.issubset(fields):
        raise ValueError("Faltan metadatos de lectura para distinguir patrones automáticos y User Loads.")
    catalog = [dict(zip(fields, flat[index:index + len(fields)])) for index in range(0, len(flat), len(fields))]
    catalog_names = {row["Name"] for row in catalog}
    manual = {row["Name"] for row in catalog if key(row["IsAuto"]) == "no"}
    if not set(names(sap.LoadPatterns.GetNameList(), "patrones completos")).issubset(catalog_names) or not manual.issubset(captured):
        raise ValueError("La tabla de patrones está filtrada o incompleta; no se pueden preservar las definiciones ajenas.")
    definitions["auto_codes"] = {row["Name"]: row["AutoLoad"] for row in catalog}
    user_table = tables[1]
    declared = {name for name, code in definitions["auto_codes"].items() if str(code).casefold() == "user loads"}
    user_names = {row[user_table["mapping"]["name"]] for row in user_table["rows"] if row.get(user_table["mapping"]["name"])}
    if not declared.issubset(user_names):
        raise ValueError("La tabla User Loads está incompleta; faltan patrones existentes y no se reemplaza su contenido.")
    return tables


def owned_rows(table, owned, *, include=True):
    name_field = table["mapping"]["name"]
    inherited = [table["mapping"][role] for role in ("at_cm", "ecc", "sets", "set", "is_auto", "guid", "type", "weight", "code")
                 if role in table["mapping"]]
    current, result, header = "", [], {}
    for row in table["rows"]:
        if row.get(name_field) and row[name_field] != current:
            header = {}
        current = row.get(name_field) or current
        for field in inherited:
            if row.get(field) not in (None, ""):
                header[field] = row[field]
        if (current in owned) == include:
            result.append({**header, **{field: value for field, value in row.items() if value not in (None, "")}, name_field: current}
                          if include else row)
    return result


def build_import(tables, plan, native_units):
    force, length = CSI_UNITS[native_units]
    force_factor, length_factor = FORCE_TF[force], LENGTH_M[length]
    result = []
    for table in tables:
        if table["key"] != USER_LOADS:
            continue
        mapping, fields = table["mapping"], table["fields"]
        rows = owned_rows(table, set(plan["patterns"]), include=False)
        for name, pattern in plan["patterns"].items():
            for index, load in enumerate(pattern["loads"]):
                diaphragm = plan["snapshot"]["diaphragms"][load["story"]]
                at_cm = "CM" if key(mapping["at_cm"]) in ("apppoint", "loadat") else "Yes"
                proposal = dict(name=name, story=load["story"], diaphragm=load["diaphragm"],
                                fx=load["fx_tf"] / force_factor, fy=load["fy_tf"] / force_factor,
                                mz=load["mz_tfm"] / (force_factor * length_factor), at_cm=at_cm if index == 0 else "",
                                ecc="0" if index == 0 else "", sets="1" if index == 0 else "", set="1",
                                x=diaphragm["cm_x_m"] / length_factor, y=diaphragm["cm_y_m"] / length_factor)
                rows.append({field: str(proposal.get(role, "")) for role, field in mapping.items()})
        labels = table["labels"]
        result.append(dict(key=table["key"], version=table["version"], fields=[labels[field] for field in fields],
                           rows=[{labels[field]: row[field] for field in fields} for row in rows]))
    return result


def apply_import(database, tables):
    for table in tables:
        flat = [row[field] for row in table["rows"] for field in table["fields"]]
        checked(database.SetTableForEditingArray(table["key"], table["version"], table["fields"], len(table["rows"]), flat),
                "preparación de " + table["key"])
    fatal, errors, warnings, info, log = values(database.ApplyEditedTables(True), "importación de tablas")
    result = dict(fatal=fatal, errors=errors, warnings=warnings, info=info, log=log)
    if fatal or errors or warnings:
        raise ValueError(f"Importación con incidencias; revise el respaldo y el registro CSI. {result}")
    return result


def verify_loads(tables, plan, native_units):
    force, length = CSI_UNITS[native_units]
    force_factor, length_factor = FORCE_TF[force], LENGTH_M[length]
    table = next(table for table in tables if table["key"] == USER_LOADS)
    mapping = table["mapping"]
    rows = owned_rows(table, set(plan["patterns"]))
    if len(rows) != sum(len(pattern["loads"]) for pattern in plan["patterns"].values()):
        raise ValueError("ETABS no conservó todas las filas de cargas generadas.")
    for name, pattern in plan["patterns"].items():
        for load in pattern["loads"]:
            matches = [row for row in rows if row[mapping["name"]] == name and row[mapping["story"]] == load["story"]
                       and row[mapping["diaphragm"]] == load["diaphragm"]]
            if len(matches) != 1:
                raise ValueError(f"No se confirmó {name}, {load['story']}.")
            row = matches[0]
            if key(row[mapping["at_cm"]]) not in ("yes", "cm", "true"):
                raise ValueError(f"No se confirmó la aplicación en el centro de masa de {name}.")
            for role in ("sets", "set"):
                if role in mapping and float(row[mapping[role]]) != 1:
                    raise ValueError(f"{name}: se requiere un solo conjunto de cargas determinista.")
            for field, expected, factor in (("fx", load["fx_tf"], force_factor), ("fy", load["fy_tf"], force_factor),
                                             ("mz", load["mz_tfm"], force_factor * length_factor), ("ecc", 0, 1)):
                if not math.isclose(float(row[mapping[field]]) * factor, expected, rel_tol=1e-8, abs_tol=1e-8):
                    raise ValueError(f"ETABS modificó {field} de {name}, {load['story']}.")
