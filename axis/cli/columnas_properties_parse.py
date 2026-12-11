"""Columnas properties parse: responsabilidad extraída del módulo handlers_columnas."""

from __future__ import annotations
import math
from pathlib import Path
from axis.core.exceptions import InvalidInput
from axis.core.database import read_csv


def _ec_from_fc(fc: float) -> float:
    if fc <= 0:
        return 0.0
    return 15000.0 * math.sqrt(fc)


def _is_numeric(s: str) -> bool:
    try:
        float(s)
        return True
    except ValueError:
        return False


def _parse_col_props_values(prop_args):
    from axis.cli.columnas_properties_values import parse_values

    return parse_values(prop_args)


def _upsert_col_props_row(
    pp: Path,
    existing: list[dict],
    fieldnames: list[str],
    story: str,
    un: str,
    values: dict,
) -> str:
    """Inserta o actualiza una fila en col_props (lista en memoria). Retorna 'agregadas'|'actualizadas'."""
    row = {
        "Story": story,
        "Unique_Name": un,
        **values,
    }
    idx = next(
        (i for i, r in enumerate(existing) if r.get("Unique_Name") == un and r.get("Story") == story),
        None,
    )
    row_clean = {k: row.get(k) for k in fieldnames}
    if idx is not None:
        existing[idx] = row_clean
        return "actualizadas"
    existing.append(row_clean)
    return "agregadas"


def _column_targets_from_esfuerzos(
    pp: Path,
    only_missing: bool = False,
) -> list[tuple[str, str]]:
    """Pares (Story, Unique_Name) desde col_esfuerzos."""
    esfuerzos = read_csv(pp, "col_esfuerzos")
    pairs: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for r in esfuerzos:
        story = str(r.get("Story", "")).strip()
        un = str(r.get("Unique_Name", "")).strip()
        if not un:
            continue
        key = (story, un)
        if key in seen:
            continue
        seen.add(key)
        pairs.append(key)
    if not only_missing:
        return sorted(pairs, key=lambda x: (x[0], x[1]))
    props = read_csv(pp, "col_props")
    defined = {(str(r.get("Story", "")).strip(), str(r.get("Unique_Name", "")).strip()) for r in props}
    return sorted([p for p in pairs if p not in defined], key=lambda x: (x[0], x[1]))


def _normalize_col_props_rows(rows: list[dict], fieldnames: list[str]) -> None:
    """Migra columna antigua 'I' a Ix/Iy y deja solo claves en fieldnames (in-place)."""
    for r in rows:
        if "I" in r:
            try:
                i_val = float(r["I"])
            except (TypeError, ValueError):
                i_val = 0
            if not str(r.get("Ix") or "").strip():
                r["Ix"] = i_val
            if not str(r.get("Iy") or "").strip():
                r["Iy"] = i_val
            del r["I"]
        for k in list(r.keys()):
            if k not in fieldnames:
                del r[k]
