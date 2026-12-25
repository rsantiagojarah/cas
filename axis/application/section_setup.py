"""Definiciones CAD comunes de secciones de concreto armado; +2 derecha y +3 arriba."""
import re


def section_layers(name):
    suffix = re.sub(r"[^\w-]", "_", name)
    return {role: f"CAS_{prefix}_{suffix}" for role, prefix in
            (("concrete", "CONCRETE"), ("holes", "HOLES"), ("bars", "BARS"), ("web_bars", "WEB_BARS"))}


def new_cad_section(name, materials, path, units):
    return {**materials, "cad": {"path": path, "units": units, "rotation_deg": 0,
                                "curve_tolerance_cm": 0.02, "layers": section_layers(name)}}
