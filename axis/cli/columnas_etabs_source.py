"""Compatibilidad de lectores históricos: captura coherente y unidades conservadas."""
from axis.data.column_capture import capture_columns


def _find_col(df_cols, preferred, keywords=None):
    names = {str(name).strip().casefold(): name for name in df_cols}
    for name in preferred:
        if name.casefold() in names:
            return names[name.casefold()]
    return next((name for name in df_cols if any(k in str(name).casefold() for k in keywords or [])), None)


def _etabs_column_forces():
    return capture_columns()["tables"]["col_esfuerzos"], "Element Forces - Columns"


def _etabs_story_forces():
    return capture_columns()["tables"]["col_story_forces"]


def _etabs_story_drifts():
    return capture_columns()["tables"]["col_drifts"]


def _etabs_story_definitions():
    return capture_columns()["tables"]["col_alturas"]
