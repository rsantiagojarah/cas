"""Capas de detalles CAD: selección explícita e independiente para cada tipo."""

import os
from pathlib import Path

ROLES = {"concrete", "holes", "bars", "web_bars"}


def validate_layers(layers):
    if not isinstance(layers, dict) or not {"concrete", "bars"}.issubset(layers) or set(layers) - ROLES:
        raise ValueError("Declare concrete, bars y, opcionalmente, holes/web_bars en cad.layers.")
    if any(not isinstance(value, str) or not value.strip() for value in layers.values()):
        raise ValueError("Cada capa CAD requiere un nombre no vacío.")
    if len({value.casefold() for value in layers.values()}) != len(layers):
        raise ValueError("Los roles de una sección requieren capas distintas, sin distinguir mayúsculas.")
    return layers


def selection_conflicts(sections, base):
    """Aísla tipos ambiguos; admite reutilizar el mismo detalle con otros materiales."""
    groups, errors = {}, {}
    for name, definition in sections.items():
        try:
            if not isinstance(definition, dict) or not isinstance(definition.get("cad"), dict):
                raise ValueError("Cada tipo requiere su selección cad con ruta y capas explícitas.")
            cad = definition["cad"]
            layers = validate_layers(cad.get("layers", {}))
            path = cad.get("path")
            if not isinstance(path, str) or not path.strip():
                raise ValueError("Indique la ruta del archivo CAD en cad.path.")
            key = os.path.normcase(str((Path(base) / path).resolve()))
            selected = {role: layer.casefold() for role, layer in layers.items()}
            for other, previous in groups.get(key, []):
                shared = set(selected.values()) & set(previous.values())
                if shared and selected != previous:
                    message = (
                        f"Capas CAD compartidas parcialmente entre {other} y {name}: {', '.join(sorted(shared))}. "
                        "Use capas propias por tipo o reutilice la misma sección en las asignaciones."
                    )
                    errors[other] = errors[name] = message
            groups.setdefault(key, []).append((name, selected))
        except (ValueError, KeyError, TypeError) as exc:
            errors[name] = str(exc)
    return errors
