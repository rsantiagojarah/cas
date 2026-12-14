"""Asistente transversal por grupos de columnas y pisos; no exige editar JSON."""
from pathlib import Path
from copy import deepcopy
from axis.cli.setup_prompts import SetupCancelled, SetupPrompt
from axis.columnas.shear_config import validate_shear_config
from axis.data.column_project import read_inputs
from axis.data.config_store import load_setup, save_setup


CHOICES = {"muros": "Edificio de muros estructurales", "dual_I": "Dual tipo I",
           "porticos": "Pórticos", "dual_II": "Dual tipo II", "gravedad": "Elemento de gravedad: capítulo 11"}


def read_config(path):
    import json

    path = Path(path).resolve()
    return validate_shear_config(json.loads(path.read_text(encoding="utf-8-sig"))), path.parent


def edit_group(prompt, config, inputs):
    targets = {f"{row['Story']} | {row['Unique_Name']}": row for row in inputs["col_props"]}
    if not targets:
        raise ValueError("Importe las columnas o registre sus propiedades antes de asignar estribos.")
    selected = prompt.select("Columnas/pisos que comparten armado y peraltes efectivos", targets, list(targets))
    first = targets[selected[0]]
    existing = {(row["story"], str(row["unique_name"]).upper()): row for row in config["columns"]}
    old = existing.get((first["Story"], str(first["Unique_Name"]).upper()), {})
    settings = dict(mode=prompt.choice("Operación", {"design": "Diseñar separaciones", "verify": "Verificar estribos adoptados"},
                                      old.get("mode", "design")),
                    rectangular_confirmed=prompt.yes("Confirmo sección rectangular prismática y ejes locales del grupo", True))
    prompt.write("V2 actúa con M3; V3 con M2. d2/d3 son peraltes efectivos adoptados para ambos sentidos.")
    from axis.columnas.shear_geometry import cad_depth_limits

    assignments = {str(item["Unique_Name"]): item for item in inputs["col_asignaciones"]}
    bounds = {}
    for label in selected:
        name = str(targets[label]["Unique_Name"])
        assignment = assignments.get(name, {})
        bundle = inputs.get("fibers", {}).get("sections", {}).get(assignment.get("Diagrama_Nominal"), {})
        for axis, limit in cad_depth_limits(bundle, assignment).items():
            bounds[axis] = min(limit, bounds.get(axis, limit))
    for axis in (2, 3):
        height = first.get(f"h{axis}")
        default = old.get(f"d{axis}_cm")
        if default is None and height:
            default = float(height)*.8
            if axis in bounds:
                default = min(default, bounds[axis])
        settings[f"d{axis}_cm"] = prompt.number(f"d{axis} efectivo adoptado [cm]", default, positive=True)
        settings[f"gravity_shear{axis}_tf"] = prompt.number(
            f"Cortante isostático por cargas transversales gravitatorias, eje {axis} [tf]",
            old.get(f"gravity_shear{axis}_tf", 0), minimum=0)
    for field, label, default in (("cover_cm", "Recubrimiento libre al estribo [cm]", 4),
                                   ("diameter_mm", "Diámetro del estribo [mm]", 8), ("fyt", "fyt [kgf/cm²]", 4200),
                                   ("legs2", "Ramas efectivas paralelas a +2", 2), ("legs3", "Ramas efectivas paralelas a +3", 2),
                                   ("hx2_cm", "Distancia máxima entre ramas resistentes V2 [cm]", 20),
                                   ("hx3_cm", "Distancia máxima entre ramas resistentes V3 [cm]", 20)):
        settings[field] = prompt.number(label, old.get(field, default), positive=True)
    settings.update(spacing_step_cm=prompt.number("Incremento constructivo de separación [cm]", old.get("spacing_step_cm", 1), positive=True),
                    minimum_spacing_cm=prompt.number("Separación mínima constructiva [cm]", old.get("minimum_spacing_cm", 5), positive=True))
    captured = inputs.get("shear_capture", {}).get("geometry", {})
    available = all(captured.get(str(targets[label]["Unique_Name"]), {}).get("clear_height_cm") for label in selected)
    use_capture = available and prompt.yes("Usar altura libre importada de ETABS para cada columna", True)
    if not use_capture:
        settings["clear_height_cm"] = prompt.number("Altura libre entre caras del grupo [cm]", old.get("clear_height_cm"), positive=True)
    if settings["mode"] == "verify":
        for field, label in (("s_end_cm", "Separación en extremos [cm]"), ("s_mid_cm", "Separación central [cm]"),
                             ("lo_cm", "Longitud de confinamiento en cada extremo [cm]")):
            settings[field] = prompt.number(label, old.get(field), positive=True)
        settings["anchorage_confirmed"] = prompt.yes("Confirmo anclaje, apoyo lateral de barras y ramas efectivas")
    for label in selected:
        target = targets[label]
        row = dict(settings, story=str(target["Story"]), unique_name=str(target["Unique_Name"]))
        # Sin CAD las dimensiones y diámetros longitudinales deben declararse.
        assignments = {str(item["Unique_Name"]): item for item in inputs["col_asignaciones"]}
        assignment = assignments.get(row["unique_name"], {})
        bundle = inputs.get("fibers", {}).get("sections", {}).get(assignment.get("Diagrama_Nominal"), {})
        if not bundle.get("definition", {}).get("bars"):
            for field, text in (("db_min_mm", "Diámetro longitudinal mínimo [mm]"), ("db_max_mm", "Diámetro longitudinal máximo [mm]")):
                row[field] = prompt.number(f"{label}: {text}", old.get(field), positive=True)
        existing[(row["story"], row["unique_name"].upper())] = row
    config["columns"] = list(existing.values())


def run_shear_setup(project, path, *, edit=False, prompt=None):
    prompt = prompt or SetupPrompt()
    try:
        inputs = read_inputs(project)
        if edit:
            config, original = load_setup(path, reader=read_config)
            config = deepcopy(config)
        else:
            config, original = dict(version=1, concrete_type="normal", systems={}, columns=[]), None
        for direction in ("X", "Y"):
            config["systems"][direction] = prompt.choice(f"Sistema estructural global {direction}", CHOICES,
                                                         config["systems"].get(direction))
        edit_group(prompt, config, inputs)
        while prompt.yes("Asignar o modificar otro grupo de columnas/pisos"):
            edit_group(prompt, config, inputs)
        backup = save_setup(path, config, original=original, validator=validate_shear_config)
        from axis.application.column_shear import activate_shear

        activate_shear(project, path)
        return f"Cortante configurado y activo: {Path(path).resolve()}" + (f"\nRespaldo: {backup}" if backup else "")
    except (SetupCancelled, KeyboardInterrupt, EOFError):
        return "Operación cancelada. No se guardaron cambios."
