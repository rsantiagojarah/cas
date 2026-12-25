"""Tipos CAD y asignaciones de columnas; misma convención local 2/3 que los muros."""
import json
from pathlib import Path

from axis.application.section_setup import new_cad_section
from axis.data.cad_layers import selection_conflicts


def template():
    return {"version": 1, "diagram_prefix": "COL_",
            "analysis": {"fiber_size_cm": 10, "angles": 24, "stations": 31, "surface_tolerance": 0.01},
            "sections": {"C1": new_cad_section("C1", {"fc": 210, "fy": 4200, "es": 2000000}, "columnas.dxf", "cm")},
            "columns": []}


def validate_config(config):
    if (type(config.get("version")) is not int or config["version"] != 1 or
            not isinstance(config.get("sections"), dict) or not config["sections"]):
        raise ValueError("Se requieren version=1 y tipos de sección en sections.")
    if not isinstance(config.get("diagram_prefix", "COL_"), str) or not config.get("diagram_prefix", "COL_").strip():
        raise ValueError("diagram_prefix debe ser un nombre no vacío.")
    if not isinstance(config.get("columns"), list):
        raise ValueError("columns debe ser una lista de asignaciones.")
    for name, definition in config["sections"].items():
        if not isinstance(name, str) or not name.strip() or not isinstance(definition, dict) or not isinstance(definition.get("cad"), dict):
            raise ValueError("Cada tipo requiere un identificador y su definición CAD.")
    seen = set()
    for row in config["columns"]:
        if not isinstance(row, dict):
            raise ValueError("Cada asignación debe ser un objeto.")
        name = row.get("unique_name")
        if not isinstance(name, str) or not name.strip() or name.strip().upper() in seen:
            raise ValueError("Cada Unique_Name requiere una única asignación no vacía.")
        seen.add(name.strip().upper())
        if row.get("section") not in config["sections"]:
            raise ValueError(f"Tipo desconocido para {name}.")
        axes = row.get("axes", {})
        if not isinstance(axes, dict) or type(axes.get("confirmed", False)) is not bool:
            raise ValueError("La referencia de ejes requiere confirmed=true/false.")
    return config


def read_config(path):
    path = Path(path).resolve()

    def invalid(value):
        raise ValueError(f"Número JSON inválido: {value}")

    config = validate_config(json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=invalid))
    conflicts = selection_conflicts(config["sections"], path.parent)
    if conflicts:
        raise ValueError("\n".join(dict.fromkeys(conflicts.values())))
    return config, path.parent
