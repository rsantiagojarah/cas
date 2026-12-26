"""Aplicación explícita con respaldo, propiedad de definiciones y verificación posterior."""

from pathlib import Path
import shutil

from axis.data.csi_api import checked, names, values
from axis.data.seismic_cases import definition_state, write_cases, write_patterns
from axis.data.seismic_definitions import model_context, validate_source_cases
from axis.data.seismic_store import fingerprint, save_json
from axis.data.seismic_tables import apply_import, build_import, owned_rows, read_tables, verify_loads


def owned_state(sap, tables, patterns, combinations):
    state = definition_state(sap, patterns, combinations)
    state["tables"] = {table["key"]: sorted(owned_rows(table, patterns), key=fingerprint) for table in tables}
    state["auto_codes"] = {name: code for table in tables for name, code in table.get("auto_codes", {}).items() if name in patterns}
    return fingerprint(state)


def plan_signature(plan):
    return fingerprint({key: plan[key] for key in ("patterns", "combinations")})


def preflight(sap, plan, ownership):
    snapshot = plan["snapshot"]
    if snapshot["model"] != model_context(sap) or snapshot["native_units"] != sap.GetPresentUnits() or not sap.GetModelIsLocked():
        raise ValueError("Modelo, unidades o bloqueo cambiaron desde la captura.")
    if validate_source_cases(sap, snapshot["spectra"], snapshot["statics"]) != snapshot["definitions"]:
        raise ValueError("Cambió la definición de los casos fuente.")
    tables = read_tables(sap)
    owned_patterns, owned_combinations = set(), set()
    if ownership:
        if ownership["model"] != snapshot["model"] or ownership["native_units"] != snapshot["native_units"]:
            raise ValueError("El registro de generación corresponde a otro modelo o unidades; use las unidades registradas.")
        owned_patterns, owned_combinations = set(ownership["patterns"]), set(ownership["combinations"])
        if owned_state(sap, tables, owned_patterns, owned_combinations) != ownership["state_hash"]:
            raise ValueError("Las definiciones generadas fueron modificadas fuera de CAS; no se sobrescriben.")
    categories = ((sap.LoadPatterns, set(plan["patterns"]), owned_patterns),
                  (sap.LoadCases, set(plan["patterns"]), owned_patterns),
                  (sap.RespCombo, set(plan["combinations"]), owned_combinations))
    for api, requested, owned in categories:
        foreign = set(names(api.GetNameList(), "definiciones existentes")) & requested - owned
        if foreign:
            raise ValueError("Conflicto con definiciones ajenas: " + ", ".join(sorted(foreign)))
    return tables, owned_patterns | set(plan["patterns"]), owned_combinations | set(plan["combinations"])


def apply_seismic(sap, plan, folder, ownership=None, *, accept_pending=False):
    if not accept_pending:
        raise ValueError("La API CSI aplica toda la cola tabular pendiente. Requiere --aceptar-tablas-pendientes.")
    tables, owned_patterns, owned_combinations = preflight(sap, plan, ownership)
    if ownership and ownership["plan_hash"] == plan_signature(plan):
        verify_loads(tables, plan, sap.GetPresentUnits())
        return dict(status="SIN_CAMBIOS", backup=ownership["backup"]), ownership
    imports = build_import(tables, plan, sap.GetPresentUnits())
    save_json(Path(folder) / "importacion_propuesta.json", imports)
    model = Path(plan["snapshot"]["model"]["path"])
    if not model.is_file():
        raise ValueError("El archivo EDB del modelo no existe; se requiere un respaldo real antes de editar.")
    checked(sap.File.Save(str(model)), "guardar el estado previo")
    backup = Path(folder) / (model.stem + "_antes_estaticos.EDB")
    shutil.copy2(model, backup)
    audit = dict(status="RESPALDADO", backup=str(backup), model=plan["snapshot"]["model"])
    status_path = Path(folder) / "aplicacion.json"
    save_json(status_path, audit)
    try:
        checked(sap.SetModelIsLocked(False), "desbloquear para crear cargas")
        if sap.GetModelIsLocked():
            raise ValueError("ETABS no desbloqueó el modelo.")
        write_patterns(sap, plan)
        audit["import_log"] = apply_import(sap.DatabaseTables, imports)
        write_cases(sap, plan)
        after = read_tables(sap)
        verify_loads(after, plan, sap.GetPresentUnits())
        for name in plan["patterns"]:
            if values(sap.LoadPatterns.GetAutoSeismicCode(name), name)[0] != "User Loads":
                raise ValueError(f"{name} no quedó definido como User Loads.")
            if values(sap.LoadPatterns.GetSelfWTMultiplier(name), name)[0] != 0:
                raise ValueError(f"{name} tiene peso propio distinto de cero.")
        if model_context(sap) != plan["snapshot"]["model"] or sap.GetPresentUnits() != plan["snapshot"]["native_units"]:
            raise ValueError("El modelo o las unidades cambiaron durante la aplicación.")
        checked(sap.File.Save(str(model)), "guardar patrones estáticos")
        manifest = dict(model=plan["snapshot"]["model"], native_units=sap.GetPresentUnits(),
                        patterns=sorted(owned_patterns), combinations=sorted(owned_combinations), backup=str(backup),
                        state_hash=owned_state(sap, after, owned_patterns, owned_combinations), plan_hash=plan_signature(plan))
        audit["status"] = "APLICADO_SIN_ANALIZAR"
        save_json(status_path, audit)
        return audit, manifest
    except BaseException as exc:
        audit.update(status="ERROR_APLICACION", error=str(exc), partial_changes_possible=True)
        save_json(status_path, audit)
        raise ValueError(f"Aplicación detenida; puede haber cambios parciales. Registro: {status_path}. Respaldo: {backup}. {exc}") from exc
