"""Normalización estricta de fuerzas ETABS: signos y coordenadas permanecen intactos."""

import numpy as np
import pandas as pd
from axis.core.exceptions import InvalidInput

DESIGN_COMBINATIONS = ("1.4CM+1.7CV", "1.25(CM+CV)+SX", "1.25(CM+CV)+SY", "0.9CM+SX", "0.9CM+SY")


def coverage_issues(records, combinations=DESIGN_COMBINATIONS, locations=("Top", "Bottom")):
    issues = []
    for story in {str(r["Story"]) for r in records}:
        available = {
            (str(r["Output Case"]).replace(" ", "").upper(), str(r.get("Location", "")).title())
            for r in records
            if str(r["Story"]) == story
        }
        required = [str(case).replace(" ", "").upper() for case in combinations]
        missing = [(case, end) for case in required for end in locations if (case, end) not in available]
        if missing:
            issues.append(f"Cobertura incompleta de {story}: faltan {len(missing)} combinaciones/extremos configurados.")
    return issues


def normalize_pier_forces(table, pier, combinations=DESIGN_COMBINATIONS):
    if table is None or table.empty:
        raise InvalidInput("No hay resultados Pier Forces.")
    aliases = {
        "outputcase": "Output Case",
        "storylabel": "Story",
        "pierlabel": "Pier",
        "loc": "Location",
        "point": "Location",
        "steptype": "Step Type",
        "stepnum": "Step Number",
        "stepnumber": "Step Number",
    }
    standard = {
        key.replace(" ", "").lower(): key
        for key in (
            "Story",
            "Pier",
            "Output Case",
            "Location",
            "P",
            "V2",
            "V3",
            "T",
            "M2",
            "M3",
            "Step Type",
            "Step Number",
        )
    }
    rename = {}
    for column in table.columns:
        key = str(column).replace("_", "").replace(" ", "").lower()
        rename[column] = aliases.get(key, standard.get(key, column))
    frame = table.rename(columns=rename).copy()
    required = ("Story", "Pier", "Output Case", "Location", "P", "V2", "V3", "T", "M2", "M3")
    missing = set(required) - set(frame.columns)
    if missing or frame.columns.duplicated().any():
        raise InvalidInput(f"Columnas ausentes o ambiguas en Pier Forces: {sorted(missing)}")
    frame = frame[frame["Pier"].astype(str).str.strip() == str(pier).strip()].copy()
    frame["Location"] = frame["Location"].astype(str).str.strip().str.title()
    frame = frame[frame["Location"].isin(("Top", "Bottom"))].copy()
    normalized_case = frame["Output Case"].astype(str).str.replace(" ", "", regex=False).str.upper()
    required = [str(case).replace(" ", "").upper() for case in combinations]
    frame = frame[normalized_case.isin(required)].copy()
    if frame.empty:
        raise InvalidInput(f"No hay fuerzas de diseño para {pier}, en Top/Bottom y combinaciones configuradas.")
    for column in ("P", "V2", "V3", "T", "M2", "M3"):
        try:
            frame[column] = pd.to_numeric(frame[column], errors="raise")
        except (ValueError, TypeError) as exc:
            raise InvalidInput(f"Fuerza {column} inválida; no se sustituye por cero.") from exc
        if not np.isfinite(frame[column].to_numpy(dtype=float)).all():
            raise InvalidInput(f"Fuerza {column} contiene NaN o infinito.")
    for column in ("Step Type", "Step Number"):
        if column not in frame:
            frame[column] = ""
    identity = ["Story", "Pier", "Output Case", "Location", "Step Type", "Step Number"]
    if frame.duplicated(identity).any():
        raise InvalidInput("Fuerzas duplicadas con la misma combinación, piso, extremo y paso.")
    frame.attrs["selection"] = "Combinaciones configuradas; ambos extremos Top/Bottom."
    return frame.reset_index(drop=True)
