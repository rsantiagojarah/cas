"""Columnas etabs source: responsabilidad extraída del módulo handlers_columnas."""

from __future__ import annotations

try:
    import pandas as pd
except ImportError:
    pd = None
from axis.core.exceptions import InvalidInput
from axis.data.etabs_table_reader import get_table


def _find_col(df_cols: list, preferred: list[str], keywords: list[str] | None = None) -> str | None:
    """Busca columna por nombre preferido o por palabras clave."""
    col_lower = {str(c).strip().lower(): c for c in df_cols}
    for p in preferred:
        if p in df_cols:
            return p
        if p.lower() in col_lower:
            return col_lower[p.lower()]
    if keywords:
        for c, orig in col_lower.items():
            if any(k in c for k in keywords):
                return orig
    return None


def _etabs_column_forces() -> tuple[list[dict], str]:
    """
    Lee Element Forces - Columns desde ETABS.
    Filtra por combinaciones de diseño. Retorna list[dict] con keys
    Story, Unique_Name, Station, Output_Case, Step_Type, P, M2, M3.
    """
    if pd is None:
        raise InvalidInput("Se requiere pandas para importar desde ETABS.")
    df = get_table(
        "Element Forces - Columns",
        log=True,
        use_cache=False,
        alternate_names=["Element Forces-Column", "Frame Forces"],
    )
    if df is None or df.empty:
        raise InvalidInput("No se pudo leer 'Element Forces - Columns' desde ETABS.")
    df = df.copy()
    cols = list(df.columns)
    c_story = _find_col(cols, ["Story", "StoryLabel"], ["story"])
    c_un = _find_col(cols, ["Unique Name", "UniqueName", "Name"], ["unique", "name"])
    c_station = _find_col(cols, ["Station", "Loc"], ["station", "loc"])
    c_case = _find_col(cols, ["Output Case", "OutputCase"], ["output", "case"])
    c_step = _find_col(cols, ["Step Type", "StepType"], ["step"])
    c_p = _find_col(cols, ["P", "P1"], ["axial", "p1"])
    c_m2 = _find_col(cols, ["M2", "M22"], ["m2", "moment"])
    c_m3 = _find_col(cols, ["M3", "M33"], ["m3", "moment"])
    if not c_un or not c_p:
        raise InvalidInput("La tabla de columnas no tiene Unique Name o P.")
    if not c_m2:
        c_m2 = c_m3
    if not c_m3:
        c_m3 = c_m2
    if not c_story:
        df["Story"] = ""
        c_story = "Story"
    combos_norm = [
        "1.4CM+1.7CV",
        "1.4CM +1.7CV",
        "1.25(CM+CV)+SX",
        "1.25(CM+CV)+SY",
        "0.9CM+SX",
        "0.9CM+SY",
    ]
    if c_case:
        df["_cn"] = df[c_case].astype(str).str.strip().str.replace(" ", "").str.upper()
        m_14 = (
            df["_cn"].str.contains("1\\.4", regex=True, na=False)
            & df["_cn"].str.contains("CM", na=False)
            & df["_cn"].str.contains("CV", na=False)
        )
        m_125 = df["_cn"].str.contains("1\\.25", regex=True, na=False) & (
            df["_cn"].str.contains("SX", na=False) | df["_cn"].str.contains("SY", na=False)
        )
        m_09 = df["_cn"].str.contains("0\\.9", regex=True, na=False) & (
            df["_cn"].str.contains("SX", na=False) | df["_cn"].str.contains("SY", na=False)
        )
        df = df[m_14 | m_125 | m_09].copy()
        df = df.drop(columns=["_cn"], errors="ignore")
    rename = {}
    if c_story:
        rename[c_story] = "Story"
    if c_un:
        rename[c_un] = "Unique_Name"
    if c_station:
        rename[c_station] = "Station"
    if c_case:
        rename[c_case] = "Output_Case"
    if c_step:
        rename[c_step] = "Step_Type"
    if c_p:
        rename[c_p] = "P"
    if c_m2:
        rename[c_m2] = "M2"
    if c_m3:
        rename[c_m3] = "M3"
    df = df.rename(columns=rename)
    for col in ["P", "M2", "M3"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    std = ["Story", "Unique_Name", "Station", "Output_Case", "Step_Type", "P", "M2", "M3"]
    for c in std:
        if c not in df.columns:
            df[c] = "" if c in ("Output_Case", "Step_Type") else 0.0
    out = df[[c for c in std if c in df.columns]].copy()
    return out.to_dict("records"), "Element Forces - Columns"


def _etabs_story_forces() -> list[dict]:
    """Lee Story Forces desde ETABS (Location = Bottom, combos de diseño)."""
    if pd is None:
        raise InvalidInput("Se requiere pandas.")
    df = get_table("Story Forces", log=True, use_cache=False)
    if df is None or df.empty:
        raise InvalidInput("No se pudo leer 'Story Forces' desde ETABS.")
    df = df.copy()
    cols = list(df.columns)
    c_story = _find_col(cols, ["Story", "StoryLabel"], ["story"])
    c_case = _find_col(cols, ["Output Case", "OutputCase"], ["output", "case"])
    c_loc = _find_col(cols, ["Location", "Loc"], ["location", "loc"])
    c_p = _find_col(cols, ["P", "P1"], ["axial"])
    c_vx = _find_col(cols, ["VX", "V2", "VX"], ["vx", "v2", "shear"])
    c_vy = _find_col(cols, ["VY", "V3", "VY"], ["vy", "v3", "shear"])
    if not c_story or not c_p:
        raise InvalidInput("Story Forces no tiene Story o P.")
    if c_loc:
        df = df[df[c_loc].astype(str).str.strip().str.lower() == "bottom"].copy()
    if c_case:
        df["_cn"] = df[c_case].astype(str).str.strip().str.replace(" ", "").str.upper()
        mask = df["_cn"].str.contains("SX|SY|1\\.4.*CM.*CV", regex=True, na=False)
        df = df[mask].copy()
        df = df.drop(columns=["_cn"], errors="ignore")
    rename = {c_story: "Story", c_case: "Output_Case", c_p: "P"}
    if c_vx:
        rename[c_vx] = "VX"
    if c_vy:
        rename[c_vy] = "VY"
    df = df.rename(columns=rename)
    for c in ["P", "VX", "VY"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        else:
            df[c] = 0.0
    return df[["Story", "Output_Case", "P", "VX", "VY"]].to_dict("records")


def _etabs_story_drifts() -> list[dict]:
    """Lee Story Drifts desde ETABS: solo SPX con Direction X y SPY con Direction Y.
    Por cada (Story, Output_Case) se guarda un solo valor: el max(Drift).
    """
    if pd is None:
        raise InvalidInput("Se requiere pandas.")
    df = get_table("Story Drifts", log=True, use_cache=False)
    if df is None or df.empty:
        raise InvalidInput("No se pudo leer 'Story Drifts' desde ETABS.")
    df = df.copy()
    cols = list(df.columns)
    c_story = _find_col(cols, ["Story", "StoryLabel"], ["story"])
    c_case = _find_col(cols, ["Output Case", "OutputCase"], ["output", "case"])
    c_drift = _find_col(cols, ["Drift", "Drift1"], ["drift"])
    c_dir = _find_col(cols, ["Direction", "Dir"], ["direction", "dir"])
    if not c_story or not c_case or not c_drift:
        raise InvalidInput("Story Drifts no tiene Story, Output Case o Drift.")
    df["_oc"] = df[c_case].astype(str).str.strip().str.upper()
    df = df[df["_oc"].isin(["SPX", "SPY"])].copy()
    if c_dir:
        df["_dir"] = df[c_dir].astype(str).str.strip().str.upper()
        df = df[((df["_oc"] == "SPX") & (df["_dir"] == "X")) | ((df["_oc"] == "SPY") & (df["_dir"] == "Y"))].copy()
        df = df.drop(columns=["_dir"], errors="ignore")
    df = df.drop(columns=["_oc"], errors="ignore")
    df = df.rename(columns={c_story: "Story", c_case: "Output_Case", c_drift: "Drift"})
    df["Drift"] = pd.to_numeric(df["Drift"], errors="coerce")
    df = df.groupby(["Story", "Output_Case"], as_index=False).agg({"Drift": "max"}).reset_index(drop=True)
    return df[["Story", "Output_Case", "Drift"]].to_dict("records")


def _etabs_story_definitions() -> list[dict]:
    """Lee Story Definitions desde ETABS (Story, Height en m)."""
    if pd is None:
        raise InvalidInput("Se requiere pandas.")
    df = get_table(
        "Story Definitions",
        log=True,
        use_cache=False,
        alternate_names=["Story Definition"],
    )
    if df is None or df.empty:
        raise InvalidInput("No se pudo leer 'Story Definitions' desde ETABS.")
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    if "story" not in df.columns or "height" not in df.columns:
        raise InvalidInput("Story Definitions sin columnas Story/Height.")
    df = df[df["story"].astype(str).str.strip().str.lower() != "base"].copy()
    df["Story"] = df["story"].astype(str).str.strip()
    df["Height"] = pd.to_numeric(df["height"], errors="coerce")
    return df[["Story", "Height"]].to_dict("records")
