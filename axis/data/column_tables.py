"""Normalización estricta de tablas de columnas; no sustituye componentes ausentes por cero."""
import math
import pandas as pd
from axis.data.plate_forces import FORCE_TF, LENGTH_M


ALIASES = {"storylabel": "Story", "story": "Story", "uniquename": "Unique_Name", "name": "Unique_Name",
           "station": "Station", "outputcase": "Output_Case", "steptype": "Step_Type", "stepnumber": "Step_Number",
           "p": "P", "p1": "P", "m2": "M2", "m22": "M2", "m3": "M3", "m33": "M3",
           "v2": "V2", "v22": "V2", "v3": "V3", "v33": "V3", "t": "T", "torsion": "T",
           "vx": "VX", "vy": "VY", "location": "Location", "drift": "Drift", "direction": "Direction"}


def normalize(frame, required):
    if frame is None or frame.empty:
        raise ValueError("La tabla requerida está vacía.")
    frame = frame.copy()
    frame = frame.rename(columns={c: ALIASES.get(str(c).replace(" ", "").replace("_", "").casefold(), c) for c in frame})
    if frame.columns.duplicated().any() or set(required) - set(frame.columns):
        raise ValueError("Campos ausentes o duplicados: " + ", ".join(sorted(set(required) - set(frame.columns))))
    return frame


def numeric(frame, columns, multiplier=1):
    for name in columns:
        frame[name] = pd.to_numeric(frame[name], errors="raise") * multiplier
        if not all(math.isfinite(value) for value in frame[name]):
            raise ValueError(f"Componente no finita: {name}.")


def column_forces(frame, force="tf", length="m"):
    required = ("Story", "Unique_Name", "Station", "Output_Case", "P", "M2", "M3")
    frame = normalize(frame, required)
    numeric(frame, ("P",), FORCE_TF[force])
    numeric(frame, ("M2", "M3"), FORCE_TF[force] * LENGTH_M[length])
    extra = [name for name in ("V2", "V3", "T") if name in frame]
    for name in extra:
        numeric(frame, (name,), FORCE_TF[force] * (LENGTH_M[length] if name == "T" else 1))
    numeric(frame, ("Station",), LENGTH_M[length])
    if (frame["Station"] < 0).any():
        raise ValueError("Station debe ser no negativa.")
    for name in ("Story", "Unique_Name", "Output_Case"):
        frame[name] = frame[name].astype(str).str.strip()
        if not frame[name].all():
            raise ValueError(f"{name} no puede estar vacío.")
    for name in ("Step_Type", "Step_Number"):
        if name not in frame:
            frame[name] = ""
        frame[name] = frame[name].fillna("").astype(str)
    return frame[[*required, "Step_Type", "Step_Number", *extra]].to_dict("records")


def story_forces(frame, force="tf"):
    frame = normalize(frame, ("Story", "Output_Case", "Location", "P", "VX", "VY"))
    frame = frame[frame.Location.astype(str).str.casefold() == "bottom"].copy()
    if frame.empty:
        raise ValueError("Sin fuerzas de piso Bottom.")
    numeric(frame, ("P", "VX", "VY"), FORCE_TF[force])
    return frame[["Story", "Output_Case", "P", "VX", "VY"]].to_dict("records")


def story_drifts(frame):
    frame = normalize(frame, ("Story", "Output_Case", "Direction", "Drift"))
    frame = frame[((frame.Output_Case.astype(str).str.upper() == "SPX") & (frame.Direction.astype(str).str.upper() == "X")) |
                  ((frame.Output_Case.astype(str).str.upper() == "SPY") & (frame.Direction.astype(str).str.upper() == "Y"))].copy()
    numeric(frame, ("Drift",))
    if frame.empty:
        raise ValueError("Sin derivas SPX/X o SPY/Y.")
    frame["Drift"] = frame["Drift"].abs()
    return frame.groupby(["Story", "Output_Case"], as_index=False).Drift.max().to_dict("records")
