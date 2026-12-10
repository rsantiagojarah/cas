"""Snapshot de fuerzas CSV/ETABS; convierte unidades sin cambiar el modelo ni las selecciones."""

from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import pandas as pd

FORCE_TF = {"tf": 1.0, "kgf": 0.001, "kN": 1 / 9.80665, "N": 1 / 9806.65, "lb": 0.00045359237, "kip": 0.45359237}
LENGTH_M = {"mm": 0.001, "cm": 0.01, "m": 1.0, "in": 0.0254, "ft": 0.3048}
CSI_UNITS = {
    1: ("lb", "in"),
    2: ("lb", "ft"),
    3: ("kip", "in"),
    4: ("kip", "ft"),
    5: ("kN", "mm"),
    6: ("kN", "m"),
    7: ("kgf", "mm"),
    8: ("kgf", "m"),
    9: ("N", "mm"),
    10: ("N", "m"),
    11: ("tf", "mm"),
    12: ("tf", "m"),
    13: ("kN", "cm"),
    14: ("kgf", "cm"),
    15: ("N", "cm"),
    16: ("tf", "cm"),
}


def convert_forces(table, force, length):
    if force not in FORCE_TF or length not in LENGTH_M:
        raise ValueError("Unidades de fuerzas no admitidas; declare force_unit y length_unit explícitos.")
    frame = table.copy()
    for column in frame.columns:
        key = str(column).replace("_", "").replace(" ", "").upper()
        if key in ("P", "V2", "V3", "T", "M2", "M3"):
            factor = FORCE_TF[force] * (LENGTH_M[length] if key in ("T", "M2", "M3") else 1)
            frame[column] = pd.to_numeric(frame[column], errors="raise") * factor
            if not all(math.isfinite(v) for v in frame[column]):
                raise ValueError(f"Fuerza no finita: {column}")
    return frame


def read_forces(source, base):
    meta = {"kind": source.get("kind"), "captured_utc": datetime.now(timezone.utc).isoformat(), "normalized_units": "tf, m"}
    if source.get("kind") == "csv":
        path = (Path(base) / source["path"]).resolve()
        frame = pd.read_csv(path, keep_default_na=False)
        force, length = source.get("force_unit"), source.get("length_unit")
        meta.update(path=str(path), file_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        if source.get("references_path"):
            reference_path = (Path(base) / source["references_path"]).resolve()
            meta["references"] = json.loads(reference_path.read_text(encoding="utf-8-sig"))
            meta["references_path"] = str(reference_path)
            meta["references_sha256"] = hashlib.sha256(reference_path.read_bytes()).hexdigest()
    elif source.get("kind") == "etabs":
        from axis.data.etabs_connection import conectar_con_etabs
        from axis.data.etabs_table_reader import clear_table_cache
        from axis.data.plate_capture import capture_pier_table
        from axis.data.plate_stories import read_story_metadata

        connection = conectar_con_etabs(preserve_units=True)
        if connection is None:
            raise ValueError("ETABS no disponible; abra un modelo analizado o use un CSV exportado.")
        sap = connection[0]
        if not sap.GetModelIsLocked():
            raise ValueError("El modelo está desbloqueado; corra su análisis en ETABS antes de capturar fuerzas.")
        unit = int(sap.GetPresentUnits())
        if unit not in CSI_UNITS:
            raise ValueError(f"Unidades CSI no reconocidas: {unit}")
        force, length = CSI_UNITS[unit]
        clear_table_cache()
        frame, meta["display_selection"] = capture_pier_table(sap, source.get("combinations"))
        if frame is None:
            raise ValueError("Falta Pier Forces; no se ejecuta análisis automáticamente.")
        meta["stories"] = read_story_metadata(sap, LENGTH_M[length])
        if source.get("reference_piers"):
            from axis.data.plate_references import read_reference_snapshot

            meta["references"] = read_reference_snapshot(sap, source["reference_piers"], LENGTH_M[length])
        if source.get("joint_contact_cases"):
            contacts, selection = capture_pier_table(sap, [], cases=source["joint_contact_cases"])
            if contacts is not None:
                normalized = convert_forces(contacts, force, length)
                aliases = {"outputcase": "Output Case", "pierlabel": "Pier", "storylabel": "Story"}
                normalized = normalized.rename(columns={c: aliases.get(str(c).replace(" ", "").lower(), c) for c in normalized})
                meta["contact_records"] = normalized.to_dict("records")
            meta["contact_display_selection"] = selection
            meta["contact_cases"] = list(source["joint_contact_cases"])
        meta.update(csi_units=unit, model=sap.GetModelFilename())
        if int(sap.GetPresentUnits()) != unit or not sap.GetModelIsLocked():
            raise ValueError("El estado o las unidades del modelo cambiaron durante la captura.")
    else:
        raise ValueError("source.kind debe ser csv o etabs.")
    meta["original_units"] = {"force": force, "length": length}
    meta["original_records"] = frame.to_dict("records")
    return convert_forces(frame, force, length), meta
