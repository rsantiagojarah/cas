"""Contratos numéricos y estados de columnas; sin archivos ni presentación."""
import math


class DesignFailure(ValueError):
    """Incumplimiento normativo comprobado, distinto de datos pendientes."""


def failure(reason):
    return {"Estado": "NO CUMPLE", "Motivo": str(reason)}


def require_verified(row, message):
    if row is not None and row.get("Estado") == "NO CUMPLE":
        raise DesignFailure(row.get("Motivo") or message)
    if row is None or is_pending(row):
        raise ValueError((row or {}).get("Motivo") or message)


def number(value, name, *, positive=False, nonnegative=False):
    if isinstance(value, bool) or value is None or str(value).strip() == "":
        raise ValueError(f"Falta {name}.")
    result = float(value)
    if not math.isfinite(result) or (positive and result <= 0) or (nonnegative and result < 0):
        raise ValueError(f"{name} debe ser finito y estar en el rango permitido.")
    return result


def key(row):
    return str(row.get("Story", "")).strip(), str(row.get("Unique_Name", "")).strip().upper()


def pending(reason):
    return {"Estado": "SIN VERIFICAR", "Motivo": str(reason)}


def is_pending(row):
    return row.get("Estado") == "SIN VERIFICAR"


def validate_properties(prop):
    if is_pending(prop):
        raise ValueError(prop.get("Motivo", "Propiedades pendientes."))
    for name in ("Ag", "Ec", "fc", "fy"):
        number(prop.get(name), name, positive=True)
    for axis in (2, 3):
        direction_properties(prop, axis)
    if prop.get("Bd_Mode") != "automatic":
        number(prop.get("Bd"), "Bd", nonnegative=True)
    for name in ("Ix", "Iy"):
        number(prop.get(name, prop.get("I")), name, positive=True)
    for name in ("h2", "h3"):
        if prop.get(name) is not None and str(prop[name]).strip():
            number(prop[name], name, positive=True)
    return prop


def direction_properties(prop, axis):
    """k/lu para flexión alrededor del eje local indicado; conserva entradas históricas comunes."""
    values = []
    for name in ("k", "lu"):
        field = f"{name}{axis}"
        value = prop.get(field)
        if value is None or str(value).strip() == "":
            field, value = name, prop.get(name)
        values.append(number(value, f"{name}{axis} ({field})", positive=True))
    return tuple(values)


def property_state(prop):
    """Reevalúa completitud después de importar/completar datos; no conserva dictámenes anteriores."""
    result = {name: value for name, value in prop.items() if name not in ("Estado", "Motivo")}
    try:
        validate_properties(result)
        result.update(Estado="VERIFICADO", Motivo="")
    except (ValueError, TypeError, KeyError) as exc:
        result.update(pending(exc))
    return result
