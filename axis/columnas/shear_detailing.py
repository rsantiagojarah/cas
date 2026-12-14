"""Separación y cuantía transversal: cortante, mínimos y confinamiento rectangular E.060."""
import math
from axis.columnas.validation import DesignFailure, number


def detailing(geometry, settings, rule, axis, strength, required):
    h2, h3 = geometry["h2"], geometry["h3"]
    diameter = number(settings["diameter_mm"], "Diámetro de estribo", positive=True) / 10
    db = geometry["db_min_mm"] / 10
    minimum_diameter = 8 if geometry["db_max_mm"] <= 15.875+1e-5 else 9.525 if geometry["db_max_mm"] <= 25.4+1e-5 else 12.7
    shear_limit = min(geometry[f"d{axis}"] / 2, 60)
    if required["Vs_Required"] > strength["Vs_Spacing_Threshold"]:
        shear_limit /= 2
    common = min(shear_limit, 16*db, 48*diameter, h2, h3)
    confinement, core = 0, geometry[f"h{5-axis}"] - 2*geometry["cover_cm"] - diameter
    if rule == "21.6":
        core = geometry[f"h{5-axis}"] - 2*geometry["cover_cm"] - diameter
        confinement = max(.3 * (geometry["Ag"] / geometry["Ach"] - 1), .09) * core * strength["fc_MPa"]
        confinement /= strength["fyt_Used"] * .0980665
        end = min(common, min(h2, h3)/3, 6*db, 10)
        middle = min(common, 10*db, 25)
    elif rule == "21.4":
        end = min(common, 8*db, min(h2, h3)/2, 10)
        middle = min(common, 30)
    else:
        end = middle = common
    return dict(S_End_Limit=end, S_Mid_Limit=middle, Ash_s_Required=confinement,
                Core_Width_cm=core, Hx_cm=settings[f"hx{axis}_cm"],
                Lo_Required=max(h2, h3, geometry["clear_height_cm"]/6, 50) if rule != "11" else 0,
                Diameter_Min_mm=minimum_diameter,
                Hx_Passes=rule != "21.6" or number(settings[f"hx{axis}_cm"], "hx", positive=True) <= 35,
                Diameter_Passes=settings["diameter_mm"] >= minimum_diameter-1e-5)


def adopt_spacing(settings, directions):
    area = math.pi * (settings["diameter_mm"] / 10) ** 2 / 4
    selected = {}
    for zone in ("End", "Mid"):
        limits = []
        for axis, (strength, required, detail) in directions.items():
            demand = max(required["Av_s_Required"], detail["Ash_s_Required"] if zone == "End" else 0)
            available = area * settings[f"legs{axis}"]
            limits.append(min(detail[f"S_{zone}_Limit"], available/demand if demand > 0 else math.inf))
        maximum = min(limits)
        if settings["mode"] == "design":
            step = number(settings["spacing_step_cm"], "Paso de separación", positive=True)
            spacing = math.floor((maximum+1e-9)/step)*step
            if spacing < settings["minimum_spacing_cm"]:
                raise DesignFailure("Armado propuesto insuficiente dentro de la separación mínima constructiva; aumente diámetro o ramas.")
        else:
            spacing = number(settings[f"s_{zone.lower()}_cm"], "Separación adoptada", positive=True)
        selected[zone] = spacing
    return area, selected
