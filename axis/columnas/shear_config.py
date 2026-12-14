"""Contrato explícito del diseño transversal; unidades de entrada cm, mm y kgf/cm²."""
from axis.columnas.validation import key, number


SYSTEMS = {"muros": "21.4", "dual_I": "21.4", "porticos": "21.6", "dual_II": "21.6", "gravedad": "11"}
SHEAR_VERSION = "e060-columns-shear-1"


def validate_shear_config(config):
    if not isinstance(config, dict) or type(config.get("version")) is not int or config["version"] != 1:
        raise ValueError("Cortante requiere version=1.")
    if config.get("concrete_type") != "normal":
        raise ValueError("El diseño transversal requiere declarar concreto de peso normal.")
    systems = config.get("systems", {})
    if any(systems.get(axis) not in SYSTEMS for axis in ("X", "Y")):
        raise ValueError("Declare el sistema X/Y: muros, dual_I, porticos, dual_II o gravedad.")
    if not isinstance(config.get("columns"), list) or not config["columns"]:
        raise ValueError("Asigne los datos de estribos al menos a una columna/piso.")
    seen = set()
    for row in config["columns"]:
        identity = key(dict(Story=row.get("story"), Unique_Name=row.get("unique_name")))
        if not all(identity) or identity in seen or any(value == "None" for value in identity):
            raise ValueError("Asignación de cortante vacía o duplicada para la columna/piso.")
        seen.add(identity)
        if row.get("mode") not in ("design", "verify"):
            raise ValueError("mode debe ser design o verify.")
        if row.get("rectangular_confirmed") is not True:
            raise ValueError("Confirme una sección rectangular prismática para este modelo de cortante.")
        for field in ("cover_cm", "diameter_mm", "fyt", "spacing_step_cm", "minimum_spacing_cm"):
            number(row.get(field), field, positive=True)
        for axis in (2, 3):
            value = number(row.get(f"legs{axis}"), f"Ramas {axis}", positive=True)
            if value != int(value) or value < 2:
                raise ValueError("Declare un número entero de ramas resistentes, no menor de dos, por dirección.")
            number(row.get(f"hx{axis}_cm"), f"hx{axis}", positive=True)
            number(row.get(f"gravity_shear{axis}_tf"), f"Cortante isostático gravitatorio {axis}", nonnegative=True)
            number(row.get(f"d{axis}_cm"), f"d{axis} efectivo adoptado", positive=True)
        for field in ("clear_height_cm", "d2_cm", "d3_cm", "db_min_mm", "db_max_mm", "h2_cm", "h3_cm"):
            if row.get(field) is not None:
                number(row[field], field, positive=True)
        if row.get("mode") == "verify":
            for field in ("s_end_cm", "s_mid_cm", "lo_cm"):
                number(row.get(field), field, positive=True)
            if row.get("anchorage_confirmed") is not True:
                raise ValueError("Confirme anclaje y disposición de las ramas efectivas del armado a verificar.")
    return config


def column_settings(config, identity):
    matches = [row for row in config.get("columns", [])
               if key(dict(Story=row.get("story", ""), Unique_Name=row.get("unique_name", ""))) == identity]
    if len(matches) != 1:
        raise ValueError("Faltan datos transversales únicos para esta columna y piso.")
    return matches[0]
