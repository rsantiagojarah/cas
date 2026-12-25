"""Conversión de resultados numéricos a valores JSON; una sola política de serialización."""


def serializable(value):
    if hasattr(value, "tolist"):
        return serializable(value.tolist())
    if isinstance(value, dict):
        return {key: serializable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serializable(item) for item in value]
    return value
