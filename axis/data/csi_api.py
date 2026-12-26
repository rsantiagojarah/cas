"""Contratos mínimos para resultados COM CSI: no abre ni modifica sesiones."""


def values(result, label):
    if not isinstance(result, (tuple, list)) or not result or result[-1] != 0:
        raise ValueError(f"ETABS no confirmó {label}: {result!r}")
    return list(result[:-1])


def checked(result, label):
    code = result[-1] if isinstance(result, (tuple, list)) else result
    if code != 0:
        raise ValueError(f"ETABS no confirmó {label}: código {code!r}.")


def names(result, label):
    count, items = values(result, label)
    items = list(items or [])
    if count != len(items) or len(set(items)) != count or any(not str(item).strip() for item in items):
        raise ValueError(f"Catálogo incompleto: {label}.")
    return items


def arrays(result, label):
    count, *columns = values(result, label)
    columns = [list(column or []) for column in columns]
    if count < 0 or any(len(column) != count for column in columns):
        raise ValueError(f"Arrays incompletos: {label}.")
    return list(zip(*columns))
