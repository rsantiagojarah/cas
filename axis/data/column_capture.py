"""Captura coherente y de solo lectura de ETABS, con referencias de ejes por columna."""
from axis.data.column_tables import column_forces, story_drifts, story_forces
from axis.data.plate_forces import CSI_UNITS, LENGTH_M
from axis.data.plate_stories import read_story_metadata
from axis.data.column_property_reader import capture_properties


def names(provider):
    count, values, code = provider.GetNameList()
    if code or len(values or []) < count:
        raise ValueError("No se pudo leer el catálogo de ETABS.")
    return list(values or [])[:count]


def capture_columns(combinations=None, *, sap=None, reader=None, bd_policy=None, include_shear=False):
    if sap is None:
        from axis.data.etabs_connection import conectar_con_etabs

        connection = conectar_con_etabs(preserve_units=True)
        if not connection:
            raise ValueError("ETABS no disponible.")
        sap = connection[0]
    if reader is None:
        from axis.data.plate_capture import capture_selected_table

        reader = capture_selected_table
    units, model, locked = int(sap.GetPresentUnits()), sap.GetModelFilename(), bool(sap.GetModelIsLocked())
    if not locked or units not in CSI_UNITS:
        raise ValueError("Se requiere un modelo analizado/bloqueado y unidades CSI reconocidas.")
    force, length = CSI_UNITS[units]
    available = names(sap.RespCombo)
    conventional = {"1.4CM+1.7CV", "1.25(CM+CV)+SX", "1.25(CM+CV)+SY", "0.9CM+SX", "0.9CM+SY"}
    chosen = combinations or [name for name in available if name.replace(" ", "").upper() in conventional] or available
    if not chosen or set(chosen) - set(available):
        raise ValueError("Declare combinaciones existentes en ETABS.")
    raw, selection = reader(sap, "Element Forces - Columns", chosen)
    forces = column_forces(raw, force, length)
    raw, _ = reader(sap, "Story Forces", chosen)
    floors = story_forces(raw, force)
    raw, _ = reader(sap, "Story Drifts", [], cases=["SPX", "SPY"])
    drifts = story_drifts(raw)
    stories = read_story_metadata(sap, LENGTH_M[length])
    heights = [{"Story": name, "Height": value["height_cm"] / 100} for name, value in stories.items() if value["height_cm"] > 0]
    frames = {}
    for un in sorted({r["Unique_Name"] for r in forces}):
        try:
            matrix, code = sap.FrameObj.GetTransformationMatrix(un)
            if code:
                raise ValueError("No se pudo leer la matriz local/global.")
            frames[un] = {"matrix": list(matrix), "source": "ETABS FrameObj.GetTransformationMatrix", "model": model}
        except Exception as exc:
            frames[un] = {"error": str(exc)}
    properties, property_sources = capture_properties(sap, forces, force, length)
    bd_context, case_forces = None, None
    if bd_policy is not None:
        from axis.data.column_bd_capture import capture_bd

        bd_context, case_forces = capture_bd(sap, chosen, bd_policy, reader, force, length)
    shear_context, shear_cases = None, None
    if include_shear:
        from axis.data.column_shear_capture import capture_shear

        shear_context, shear_cases = capture_shear(sap, chosen, frames, reader, force, length)
    if (int(sap.GetPresentUnits()), sap.GetModelFilename(), bool(sap.GetModelIsLocked())) != (units, model, locked):
        raise ValueError("Cambió el estado del modelo durante la captura.")
    snapshot = {"tables": {"col_esfuerzos": forces, "col_story_forces": floors, "col_drifts": drifts,
                       "col_alturas": heights, "col_props": properties},
            "frames": frames, "metadata": {"model": model, "csi_units": units, "combinations": chosen,
                                          "selection": selection, "properties": property_sources}}
    if bd_context is not None:
        snapshot["bd"] = bd_context
        snapshot["tables"]["col_casos_bd"] = case_forces
    if shear_context is not None:
        snapshot["shear_capture"] = shear_context
        snapshot["tables"]["col_casos_cortante"] = shear_cases
    return snapshot
