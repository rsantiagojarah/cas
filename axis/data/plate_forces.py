"""Snapshot de fuerzas CSV/ETABS; convierte unidades sin cambiar el modelo ni las selecciones."""

from datetime import datetime, timezone
import hashlib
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
    elif source.get("kind") == "etabs":
        from axis.data.etabs_connection import conectar_con_etabs
        from axis.data.etabs_table_reader import get_table, clear_table_cache

        connection = conectar_con_etabs()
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
        frame = get_table("Pier Forces", log=False, use_cache=False)
        stories = get_table("Story Definitions", log=False, use_cache=False)
        if frame is None or stories is None:
            raise ValueError("Faltan Pier Forces o Story Definitions; no se ejecuta análisis automáticamente.")
        meta["stories"] = {}
        normalized = {str(c).replace(" ", "").lower(): c for c in stories.columns}
        for _, row in stories.iterrows():
            name = str(row[normalized["story"]])
            meta["stories"][name] = {
                "height_cm": float(row[normalized["height"]]) * LENGTH_M[length] * 100,
                "elevation_cm": float(row[normalized["elevation"]]) * LENGTH_M[length] * 100,
            }
        meta.update(csi_units=unit, model=sap.GetModelFilename())
        if int(sap.GetPresentUnits()) != unit or not sap.GetModelIsLocked():
            raise ValueError("El estado o las unidades del modelo cambiaron durante la captura.")
    else:
        raise ValueError("source.kind debe ser csv o etabs.")
    meta["original_units"] = {"force": force, "length": length}
    meta["original_records"] = frame.to_dict("records")
    return convert_forces(frame, force, length), meta
