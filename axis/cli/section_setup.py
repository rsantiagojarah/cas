"""Preguntas reutilizables de materiales y selección CAD por tipo."""
from axis.application.section_setup import new_cad_section


def materials(prompt, defaults=None):
    defaults = defaults or {}
    return {
        "fc": prompt.number("f'c (kgf/cm²)", defaults.get("fc", 210), positive=True),
        "fy": prompt.number("fy (kgf/cm²)", defaults.get("fy", 4200), positive=True),
        "es": prompt.number("Es (kgf/cm²)", defaults.get("es", 2000000), positive=True),
    }


def cad_type(prompt, name, definition):
    prompt.write(f"Tipo {name}: dibujo +2 a la derecha y +3 hacia arriba; cotas y rótulos en otra capa.")
    cad = definition["cad"]
    cad["path"] = prompt.required("Archivo CAD", cad["path"]).strip('"')
    cad["units"] = prompt.choice("Unidades CAD", {"mm": "milímetros", "cm": "centímetros", "m": "metros"}, cad["units"])
    cad["rotation_deg"] = prompt.number("Giro propio del dibujo CAD (grados)", cad.get("rotation_deg", 0))
    prompt.write("Capas: " + ", ".join(f"{role}={layer}" for role, layer in cad["layers"].items()))
    if prompt.yes("Personalizar nombres de capas"):
        for role, layer in cad["layers"].items():
            cad["layers"][role] = prompt.required(f"Capa {role}", layer)
    return definition
