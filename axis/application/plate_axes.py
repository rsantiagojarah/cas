"""Correspondencias demostrables por datos nativos; nunca se ajustan al D/C obtenido."""

import math
import numpy as np
from shapely.geometry import Polygon
from axis.data.plate_config import check_axes
from axis.data.cad_sections import SCALES


def match_sd(bundle, reference, rotation):
    if "error" in reference:
        raise ValueError(reference["error"])
    definition = bundle["definition"]
    if len(definition["regions"]) != 1 or definition["regions"][0][1]:
        raise ValueError("La homologación SD requiere el mismo polígono sin huecos.")
    points = np.asarray(reference["polygon_cm"], dtype=float)
    if points.ndim != 2 or points.shape[1] != 2 or len(points) < 3 or not np.isfinite(points).all():
        raise ValueError("Contorno de referencia SD inválido.")
    native = Polygon(points)
    if not native.is_valid or native.area <= 0:
        raise ValueError("Contorno de referencia SD cruzado o vacío.")
    actual = Polygon(definition["regions"][0][0])
    angle = math.radians(rotation)
    matrix = np.array([[math.cos(angle), math.sin(angle)], [-math.sin(angle), math.cos(angle)]])
    native_center = np.array(native.centroid.coords[0])
    actual_center = np.array(actual.centroid.coords[0])
    rotated = Polygon((np.asarray(reference["polygon_cm"]) - native_center) @ matrix.T)
    centered = Polygon(np.asarray(definition["regions"][0][0]) - actual_center)
    if rotated.hausdorff_distance(centered) > 1e-4 or rotated.symmetric_difference(centered).area > 1e-3:
        raise ValueError("El contorno CAD no coincide con la sección SD asignada en sus ejes 2/3.")
    native_bars = np.asarray(reference["bars_cm"], dtype=float).copy()
    if native_bars.ndim != 2 or native_bars.shape[1] != 3 or not np.isfinite(native_bars).all() or np.any(native_bars[:, 2] <= 0):
        raise ValueError("Barras de referencia SD inválidas.")
    native_bars[:, :2] = (native_bars[:, :2] - native_center) @ matrix.T
    actual_bars = np.array([[b["x"] - actual_center[0], b["y"] - actual_center[1], b["diameter"]] for b in definition["bars"]])
    if len(actual_bars) != len(native_bars):
        raise ValueError("El acero CAD no coincide con las barras de la sección SD asignada.")
    remaining = list(native_bars)
    for bar in actual_bars:
        index = next((i for i, other in enumerate(remaining) if np.allclose(bar, other, atol=1e-4, rtol=0)), None)
        if index is None:
            raise ValueError("Las posiciones o diámetros CAD no coinciden con SD; no se infiere un giro.")
        remaining.pop(index)


def model_orientation(native, section, placement, location):
    if native.get("planar") is not True:
        if abs(placement) > 1e-8:
            raise ValueError("No se puede comprobar la colocación girada sin geometría analítica planar.")
        return False
    dimensions = native.get(location + "_dimensions_cm")
    if not dimensions or not all(math.isfinite(v) and v > 0 for v in dimensions):
        raise ValueError("Faltan dimensiones nativas para comprobar la orientación.")
    angle = math.radians(placement)
    matrix = np.array([[math.cos(angle), -math.sin(angle)], [math.sin(angle), math.cos(angle)]])
    spans = np.ptp(np.asarray(section["polygon_cm"], dtype=float) @ matrix.T, axis=0)
    if (dimensions[0] - dimensions[1]) * (spans[0] - spans[1]) < -1e-4:
        raise ValueError("La sección SD tiene intercambiadas sus direcciones larga/corta respecto al pier analítico.")
    return True


def resolve_axes(axes, config, wall, floor, force, bundle, metadata, *, preliminary=False):
    mode = axes.get("mode", "manual")
    if mode == "manual":
        return {**axes, **check_axes(axes), "source": "manual"}
    reference = metadata.get("references", {})
    if reference.get("error") and mode == "section_designer":
        raise ValueError(reference["error"])
    pier = reference.get("piers", {}).get(wall["pier"], {})
    if pier.get("error"):
        raise ValueError(pier["error"])
    native = pier.get("stories", {}).get(floor["name"])
    if not native or native.get("vertical") is not True or force["Location"] not in ("Top", "Bottom"):
        raise ValueError("Falta una referencia nativa de pier vertical para este piso y extremo.")
    cad = config["sections"][floor["section"]]["cad"]
    rotation = float(cad.get("rotation_deg", 0))
    origin = native[force["Location"]]
    if mode == "section_designer":
        name = axes.get("section_name")
        if not name or native.get("sections", {}).get(force["Location"]) != name:
            raise ValueError("La sección SD declarada no está asignada a este pier, piso y extremo.")
        section = reference.get("sections", {}).get(name)
        if not section:
            raise ValueError("Falta la geometría SD nativa para homologar los ejes.")
        if not preliminary:
            match_sd(bundle, section, rotation)
        placement = float(axes.get("placement_rotation_deg", 0))
        if not math.isfinite(placement):
            raise ValueError("La colocación de la sección debe ser finita.")
        orientation_checked = model_orientation(native, section, placement, force["Location"])
        rotation += placement
        d2, d3 = 0.0, 0.0
        origin_rule = "centroide de diseño SD asignado al origen de resultantes del pier"
    elif mode == "global_cad":
        placement, orientation_checked = 0.0, True
        if cad.get("units") not in SCALES:
            raise ValueError("Faltan unidades CAD para la correspondencia global.")
        center = np.asarray(bundle["cad"]["origin_cad"]) * SCALES[cad["units"]] / 100
        delta = center - np.asarray(origin[:2])
        angle = math.radians(native["axis_angle_deg"])
        d2, d3 = math.cos(angle) * delta[0] + math.sin(angle) * delta[1], -math.sin(angle) * delta[0] + math.cos(angle) * delta[1]
        rotation -= native["axis_angle_deg"]
        origin_rule = "centroide CAD en coordenadas globales menos centroide nativo del extremo"
    else:
        raise ValueError("Modo de referencia desconocido: manual, section_designer o global_cad.")
    resolved = dict(confirmed=True, rotation_deg=rotation, d2_m=float(d2), d3_m=float(d3))
    check_axes(resolved)
    return {
        **resolved,
        "source": mode,
        "section_name": axes.get("section_name"),
        "origin_rule": origin_rule,
        "pier_axis_global_deg": native["axis_angle_deg"],
        "pier_origin_global_m": origin,
        "location": force["Location"],
        "geometry_matched": mode == "section_designer" and not preliminary,
        "placement_rotation_deg": placement,
        "placement_source": axes.get("placement_source"),
        "model_orientation_checked": orientation_checked,
    }
