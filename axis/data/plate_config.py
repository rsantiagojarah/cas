"""Configuración versionada de placas; nombres físicos, unidades y ejes obligatorios."""

import json
import math
from pathlib import Path


def positive(value, name, zero=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0 or (not zero and value == 0):
        raise ValueError(f"{name} debe ser numérico, finito y {'no negativo' if zero else 'positivo'}.")
    return value


def read_config(path):
    path = Path(path).resolve()

    def invalid_constant(value):
        raise ValueError(f"Número JSON inválido: {value}")

    config = json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=invalid_constant)
    return validate_config(config), path.parent


def validate_config(config):
    """Valida el contrato compartido sin leer archivos ni completar datos ficticios."""
    if config.get("version") != 1 or not config.get("walls") or not isinstance(config.get("sections"), dict):
        raise ValueError("Configuración versión 1: se requieren walls y sections.")
    if not config.get("combinations") or not all(isinstance(v, str) and v.strip() for v in config["combinations"]):
        raise ValueError("Declare las combinaciones ETABS exactas del proyecto.")
    keys = [v.replace(" ", "").upper() for v in config["combinations"]]
    if len(set(keys)) != len(keys):
        raise ValueError("Combinaciones duplicadas.")
    names = [wall.get("pier") for wall in config["walls"]]
    if any(not isinstance(name, str) or not name.strip() for name in names) or len(names) != len(set(names)):
        raise ValueError("Cada placa requiere un Pier único y no vacío.")
    for wall in config["walls"]:
        floors = wall.get("stories", [])
        if not floors or len({f.get("name") for f in floors}) != len(floors):
            raise ValueError(f"Pisos ausentes o repetidos para {wall['pier']}.")
        for floor in floors:
            if not floor.get("name") or floor.get("section") not in config["sections"]:
                raise ValueError(f"Piso o sección sin correspondencia en {wall['pier']}.")
    return config


def check_axes(axes, *, require_confirmation=True):
    if (require_confirmation and axes.get("confirmed") is not True) or not {"rotation_deg", "d2_m", "d3_m"}.issubset(axes):
        raise ValueError("Confirme los ejes y el origen ETABS respecto al centroide de la sección CAD.")
    values = {name: float(axes[name]) for name in ("rotation_deg", "d2_m", "d3_m")}
    if not all(math.isfinite(value) for value in values.values()):
        raise ValueError("Ejes con valores no finitos.")
    return values
