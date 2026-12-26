"""Patrón estático adoptado a partir de envolventes espectrales; unidades tf y m."""

import math

from axis.sismico.cortante_minima import evaluar_cortante_minima


METHOD = "diferencias_cortantes_espectrales_v1"


def finite(value, label, *, positive=False):
    try:
        value = float(value)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"{label}: se requiere un número finito.") from exc
    if not math.isfinite(value) or (positive and value <= 0):
        raise ValueError(f"{label}: valor inválido.")
    return value


def floor_forces(stories, shears, static_base, *, direction, ia, ip):
    """Orden ascendente físico; no interpreta máximos modales como estados simultáneos."""
    if direction not in ("X", "Y"):
        raise ValueError("Dirección debe ser X o Y.")
    ia, ip = finite(ia, "Ia", positive=True), finite(ip, "Ip", positive=True)
    if ia > 1 or ip > 1:
        raise ValueError("Ia e Ip deben estar entre cero y uno.")
    ordered = sorted(stories, key=lambda name: finite(stories[name]["elevation_m"], "Elevación"))
    levels = [float(stories[name]["elevation_m"]) for name in ordered]
    if not ordered or len(set(levels)) != len(ordered) or set(shears) != set(ordered):
        raise ValueError("Faltan cortantes de pisos, hay pisos repetidos o elevaciones coincidentes.")
    envelope = [abs(finite(shears[name], f"Cortante {name}", positive=False)) for name in ordered]
    if envelope[0] <= 0:
        raise ValueError("El cortante basal dinámico debe ser distinto de cero.")
    static_base = abs(finite(static_base, "Cortante basal estático"))
    if static_base <= 0:
        raise ValueError("El cortante basal estático debe ser distinto de cero.")
    key = direction.lower()
    basal_key = "cortante_basal_" + key
    check = evaluar_cortante_minima({basal_key: static_base}, {basal_key: envelope[0]}, {}, ia=ia, ip=ip)[key]
    if check["estado"] != "verificado":
        raise ValueError("Falta la verificación del cortante mínimo.")
    minimum = check["cortante_minima_requerida"]
    target = max(envelope[0], minimum)
    gamma = target / envelope[0]
    rows = []
    for index, name in enumerate(ordered):
        above = envelope[index + 1] if index + 1 < len(ordered) else 0.0
        force = (envelope[index] - above) * gamma
        if force < 0:
            raise ValueError(f"Envolvente no monótona en {name}: produciría fuerza negativa; no se recorta ni cambia su signo.")
        rows.append(dict(story=name, elevation_m=levels[index], spectral_shear_tf=envelope[index],
                         target_shear_tf=envelope[index] * gamma, force_tf=force))
    if not math.isclose(math.fsum(row["force_tf"] for row in rows), target, rel_tol=1e-10, abs_tol=1e-9):
        raise ValueError("El patrón no conserva el equilibrio basal.")
    numeric_check = {name: value for name, value in check.items() if name != "tabla"}
    return dict(direction=direction, method=METHOD, rows=rows, minimum=numeric_check,
                captured_base_tf=envelope[0], target_base_tf=target, adjustment=gamma, ia=ia, ip=ip)


def load_patterns(directions, diaphragms, *, eccentricity=0.05):
    """Fx/Fy globales; Mz=r×F. La torsión accidental se aplica una sola vez."""
    eccentricity = finite(eccentricity, "Excentricidad")
    if not 0 <= eccentricity <= 0.2:
        raise ValueError("Excentricidad fuera del intervalo admitido [0, 0.20].")
    patterns = {}
    variants = (("E0", 0), ("EP", 1), ("EM", -1)) if eccentricity else (("E0", 0),)
    for axis, result in directions.items():
        for suffix, sign in variants:
            name = f"CAS_ES_{axis}_{suffix}"
            loads = []
            for row in result["rows"]:
                diaphragm = diaphragms[row["story"]]
                width = finite(diaphragm["width_y_m" if axis == "X" else "width_x_m"], "Dimensión perpendicular",
                               positive=True)
                force = row["force_tf"]
                torsion = sign * eccentricity * width * force * (-1 if axis == "X" else 1)
                loads.append(dict(story=row["story"], diaphragm=diaphragm["name"], fx_tf=force if axis == "X" else 0.0,
                                  fy_tf=force if axis == "Y" else 0.0, mz_tfm=torsion))
            patterns[name] = dict(direction=axis, eccentricity_sign=sign, eccentricity=eccentricity, loads=loads)
    return patterns
