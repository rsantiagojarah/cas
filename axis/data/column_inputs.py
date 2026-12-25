"""Entradas manuales de columnas validadas y publicadas bajo el mismo bloqueo."""
from axis.columnas.validation import number, validate_properties
from axis.core.exceptions import InvalidInput
from axis.data.column_project import encode_csv, publish


def write_column_csv(project, rows, kind, fieldnames=None):
    try:
        for row in rows:
            if kind == "col_props":
                if row.get("Estado") != "SIN VERIFICAR":
                    validate_properties(row)
                else:
                    for name in ("k", "lu", "k2", "k3", "lu2", "lu3", "Ix", "Iy", "Ag", "Ec", "Bd", "fc", "fy", "h2", "h3"):
                        if row.get(name) is not None and str(row[name]).strip():
                            number(row[name], name, positive=name != "Bd", nonnegative=name == "Bd")
            elif kind == "col_esfuerzos":
                number(row.get("Station"), "Station", nonnegative=True)
                for name in ("P", "M2", "M3"):
                    number(row.get(name), name)
                for name in ("V2", "V3", "T"):
                    if row.get(name) is not None and str(row[name]).strip():
                        number(row[name], name)
            elif kind == "col_story_forces":
                for name in ("P", "VX", "VY"):
                    number(row.get(name), name)
            elif kind == "col_drifts":
                number(row.get("Drift"), "Drift", nonnegative=True)
            elif kind == "col_alturas":
                number(row.get("Height"), "Altura", positive=True)
            elif kind == "col_factor_r":
                if min(number(row.get(name), name) for name in ("R_X", "R_Y")) < 1:
                    raise ValueError("R debe ser no menor que uno.")
        publish(project, {f"elements/{kind}.csv": encode_csv(rows)})
    except (ValueError, OSError) as exc:
        raise InvalidInput(str(exc)) from exc
