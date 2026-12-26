"""Elevaciones físicas desde Story.GetStories; no dependen del esquema de tablas."""

import math


def read_story_metadata(sap, length_m):
    result = sap.Story.GetStories()
    if len(result) != 9 or result[-1] != 0:
        raise ValueError("ETABS no pudo leer las elevaciones y alturas físicas de los pisos.")
    count, names, elevations, heights = result[:4]
    if count < 1 or not names or len(names) not in (count, count + 1):
        raise ValueError("Catálogo de pisos ETABS vacío o incompleto.")
    if len(elevations) != len(names) or len(heights) != len(names) or len(set(names)) != len(names):
        raise ValueError("Nombres, elevaciones y alturas ETABS incompatibles.")
    stories = {}
    for name, elevation, height in zip(names, elevations, heights):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Piso ETABS sin nombre físico.")
        if not all(math.isfinite(value) for value in (elevation, height)) or height < 0:
            raise ValueError("Elevación o altura ETABS inválida.")
        stories[name] = {"height_cm": height * length_m * 100, "elevation_cm": elevation * length_m * 100}
    return stories


def lowest_story(metadata):
    active = {name: row for name, row in metadata.items() if row["height_cm"] > 0}
    if not active:
        raise ValueError("No hay pisos físicos con altura positiva.")
    return min(active, key=lambda name: active[name]["elevation_cm"])
