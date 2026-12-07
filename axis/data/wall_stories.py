"""Adaptación de historias y fuerzas fuente; conserva nombres y valores exportados."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.data.etabs_table_reader import get_table
import pandas as pd


def contact_forces(
    pier_name: str,
    stories_sorted: list,
) -> dict[int, tuple[float, float]]:
    """Pcm y Nu = 0,9·Pcm por piso para juntas (11.7.4.3).

    Pier Forces: Pier, Location Bottom, Output Case en {Dead, CM} (nom. ETABS).
    Por cada Story: Pcm (Tn) = mínima compresión de contacto disponible entre filas Dead/CM.
    Nu_kg = 0,9 × Pcm_tn × 1000.  Claves: número de piso 1..n alineado con stories_sorted.
    """
    df = get_table("Pier Forces", log=True)
    if df is None or df.empty:
        return {}
    df = df.copy()
    cols_orig = list(df.columns)
    col_lower = {str(c).strip().lower(): c for c in cols_orig}

    def find_col(preferred, keywords=None):
        for p in preferred:
            if p in cols_orig:
                return p
            if p.lower() in col_lower:
                return col_lower[p.lower()]
        if keywords:
            for c, orig in col_lower.items():
                if any(k in c for k in keywords):
                    return orig
        return None

    c_story = find_col(["Story", "StoryLabel"], ["story"])
    c_pier = find_col(["Pier", "PierLabel"], ["pier"])
    c_case = find_col(["Output Case", "OutputCase"], ["output", "case"])
    c_loc = find_col(["Location", "Loc", "Point"], ["location", "loc"])
    c_p = find_col(["P", "P1"], ["axial"])
    if not c_story or not c_pier or not c_p or not c_case:
        return {}

    pier_f = str(pier_name).strip()
    df = df[df[c_pier].astype(str).str.strip() == pier_f]
    if df.empty:
        return {}
    if c_loc:
        df = df[df[c_loc].astype(str).str.strip().str.lower() == "bottom"]
    if df.empty:
        return {}

    cn = df[c_case].astype(str).str.strip().str.upper().str.replace(" ", "").str.replace("_", "")
    # Dead load + CM (carga muerta) según nombres típicos ETABS
    mask = cn.isin(["DEAD", "CM", "DEADLOAD", "D", "DL"])
    if not mask.any():
        mask = cn.str.contains("DEAD", na=False) | (cn == "CM")
    df = df.loc[mask]
    if df.empty:
        return {}
    df[c_p] = pd.to_numeric(df[c_p], errors="coerce")

    out: dict[int, tuple[float, float]] = {}
    for idx, story in enumerate(stories_sorted, 1):
        sub = df[df[c_story].astype(str) == str(story)]
        if sub.empty:
            continue
        pcm_tn = max(0.0, -float(sub[c_p].max()))
        nu_kg = 0.9 * pcm_tn * 1000.0
        out[idx] = (pcm_tn, nu_kg)
    return out


def story_definitions():
    """Lee Story Definitions de ETABS y devuelve alturas y elevaciones."""
    story_df = get_table("Story Definitions", log=True)
    if story_df is None or story_df.empty:
        raise InvalidInput("No se pudo leer 'Story Definitions'.")
    story_df = story_df.copy()
    story_df.columns = [str(c).strip().lower() for c in story_df.columns]
    if "story" not in story_df.columns or "height" not in story_df.columns:
        raise InvalidInput("'Story Definitions' sin columnas 'Story'/'Height'.")

    alturas = {}
    elevaciones = {}
    for _, fila in story_df.iterrows():
        sn = str(fila["story"])
        try:
            alturas[sn] = float(fila["height"])
        except (TypeError, ValueError):
            continue
        if "elevation" in story_df.columns:
            try:
                elevaciones[sn] = float(fila["elevation"])
            except (TypeError, ValueError):
                pass
    return alturas, elevaciones


def reference_floors(df, nombre, alturas, elevaciones):
    """Calcula envolvente critica por piso a partir del DataFrame filtrado."""
    stories_in_df = df["Story"].astype(str).unique().tolist()
    if elevaciones:
        stories_sorted = sorted(stories_in_df, key=lambda s: elevaciones.get(s, 0.0))
    else:
        try:
            stories_sorted = sorted(stories_in_df, key=lambda s: float("".join(ch for ch in s if ch.isdigit() or ch == ".") or "0"))
        except Exception:
            stories_sorted = sorted(stories_in_df)

    pisos_raw = []
    for idx, story in enumerate(stories_sorted, 1):
        sub = df[df["Story"].astype(str) == story]
        hm_val = alturas.get(story, 0.0)
        if hm_val <= 0:
            raise InvalidInput(f"Sin altura para Story '{story}'.")
        # Envolvente: máximo en compresión (min P) y máximos en valor absoluto para V y M de TODAS las combinaciones
        critical = sub.loc[sub["M3"].abs().idxmax()]
        Pu_tn = critical["P"]
        Vu_tn = critical["V2"]
        Mu_tnm = critical["M3"]
        hm_cm = hm_val * 100.0

        pisos_raw.append(
            {
                "muro": nombre,
                "piso": idx,
                "Story": story,
                "hm": hm_cm,
                "Combinacion": str(critical["Output Case"]),
                "Location": str(critical.get("Location", "")),
                "Pu": float(Pu_tn),
                "Vu": float(Vu_tn),
                "Mu": float(Mu_tnm),
                "Mn_manual": "",
                "c": "",
            }
        )
    return pisos_raw
