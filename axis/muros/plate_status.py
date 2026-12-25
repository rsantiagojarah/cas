"""Estados comunes del diseño de placas; sin inferir aprobación de datos ausentes."""


def check(name, ok, demand=None, capacity=None, unit="", note=""):
    return dict(
        name=name,
        state="SIN VERIFICAR" if ok is None else ("CUMPLE" if ok else "NO CUMPLE"),
        demand=demand,
        capacity=capacity,
        unit=unit,
        note=note,
    )


def status(checks):
    states = {item["state"] for item in checks}
    return "NO CUMPLE" if "NO CUMPLE" in states else ("SIN VERIFICAR" if "SIN VERIFICAR" in states else "CUMPLE")
