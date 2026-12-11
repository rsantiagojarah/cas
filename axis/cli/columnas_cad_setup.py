"""Asistente de tipos CAD de columnas con preguntas y materiales compartidos."""
from copy import deepcopy
from pathlib import Path
from uuid import uuid4
from axis.application.section_setup import new_cad_section
from axis.cli.setup_prompts import SetupCancelled, SetupPrompt
from axis.cli.section_setup import cad_type, materials
from axis.core.database import read_csv
from axis.data.column_cad_config import read_config, template, validate_config
from axis.data.config_store import load_setup, save_setup


def targets(project):
    result = {}
    for kind in ("col_esfuerzos", "col_props"):
        for row in read_csv(project, kind):
            name, story = str(row["Unique_Name"]), str(row.get("Story", ""))
            result[f"{story} | {name}"] = {"unique_name": name, "story": story}
    return result


def assign_group(prompt, config, catalog):
    if not catalog:
        prompt.write("Importe columnas o registre propiedades para asignar elementos.")
        return
    stories = list(dict.fromkeys(row["story"] for row in catalog.values()))
    selected_stories = prompt.select("Pisos", stories, stories)
    available = [label for label, row in catalog.items() if row["story"] in selected_stories]
    selected = prompt.select("Columnas a asignar", available, available)
    options = {str(i): name for i, name in enumerate(config["sections"], 1)}
    section = options[prompt.choice("Tipo de sección", options)]
    existing = {row["unique_name"]: row for row in config["columns"]}
    for label in selected:
        target = catalog[label]
        row = existing.get(target["unique_name"])
        if row is None:
            row = {**target, "section": section, "axes": {"confirmed": False, "rotation_deg": 0, "d2_m": 0, "d3_m": 0}}
        elif row["section"] != section:
            row["section"] = section
            row["axes"] = {**row.get("axes", {}), "confirmed": False}
        existing[target["unique_name"]] = row
    config["columns"] = list(existing.values())


def edit_axes(prompt, config):
    rows = {f"{row.get('story', '')} | {row['unique_name']}": row for row in config["columns"]}
    if not rows:
        prompt.write("Asigne al menos una columna.")
        return
    selected = prompt.select("Columnas que comparten referencia CAD-ETABS", rows, list(rows))
    first = rows[selected[0]].get("axes", {})
    prompt.write("+2 derecha, +3 arriba; d2/d3: centroide de sección menos origen ETABS, en ejes locales ETABS.")
    axes = {"rotation_deg": prompt.number("Giro de la referencia del diagrama (grados)", first.get("rotation_deg", 0)),
            "d2_m": prompt.number("d2 (m)", first.get("d2_m", 0)), "d3_m": prompt.number("d3 (m)", first.get("d3_m", 0))}
    axes["confirmed"] = prompt.yes("He comprobado los ejes y el origen de todas las columnas seleccionadas")
    axes["revision"] = uuid4().hex
    for label in selected:
        rows[label]["axes"] = dict(axes)


def edit_type(prompt, config):
    options = {str(i): name for i, name in enumerate(config["sections"], 1)}
    options["+"] = "Añadir tipo"
    choice = prompt.choice("Tipo CAD", options)
    if choice == "+":
        name = prompt.required("Nombre del nuevo tipo")
        if name in config["sections"]:
            raise ValueError("Ese tipo ya existe.")
        reference = next(iter(config["sections"].values()))
        definition = new_cad_section(name, materials(prompt, reference), reference["cad"]["path"], reference["cad"]["units"])
    else:
        name = options[choice]
        definition = deepcopy(config["sections"][name])
    previous = deepcopy(definition["cad"])
    config["sections"][name] = cad_type(prompt, name, definition)
    if previous != definition["cad"]:
        for row in config["columns"]:
            if row["section"] == name:
                row["axes"] = {**row.get("axes", {}), "confirmed": False}


def run_setup(project, path, *, edit=False, prompt=None):
    prompt = prompt or SetupPrompt()
    path = Path(path).resolve()
    if not edit and path.exists():
        raise ValueError("El archivo ya existe; use columna editar.")
    prompt.write("Tipos CAD de columnas. Enter conserva valores; /cancelar termina sin guardar.")
    try:
        catalog = targets(project)
        if edit:
            config, original = load_setup(path, reader=read_config)
        else:
            config, original = template(), None
            common = materials(prompt)
            cad_path = prompt.required("Archivo CAD común", "columnas.dxf").strip('"')
            units = prompt.choice("Unidades del dibujo", {"mm": "milímetros", "cm": "centímetros", "m": "metros"}, "cm")
            names = prompt.names("Tipos de sección separados por comas", "C1")
            config["sections"] = {name: cad_type(prompt, name, new_cad_section(name, common, cad_path, units)) for name in names}
            if catalog:
                assign_group(prompt, config, catalog)
                while prompt.yes("Asignar otro tipo a un grupo"):
                    assign_group(prompt, config, catalog)
                if prompt.yes("Definir ahora la correspondencia CAD-ETABS"):
                    edit_axes(prompt, config)
        menu = {"0": "Guardar", "1": "Materiales por tipos", "2": "Editar o añadir tipo CAD",
                "3": "Asignar tipos por pisos/columnas", "4": "Ejes y origen",
                "5": "Parámetros numéricos", "6": "Prefijo de diagramas", "c": "Cancelar"}
        while True:
            prompt.write("Tipos: " + ", ".join(config["sections"]))
            for name in config["sections"]:
                count = sum(row["section"] == name for row in config["columns"])
                prompt.write(f"  {name}: {count} columnas; {config['sections'][name]['cad']['path']}")
            pending = sum(row.get("axes", {}).get("confirmed") is not True for row in config["columns"])
            prompt.write(f"Referencias CAD-ETABS pendientes: {pending}")
            action = prompt.choice("Editar configuración", menu, "0")
            try:
                if action == "0":
                    from axis.data.cad_layers import selection_conflicts

                    errors = selection_conflicts(config["sections"], path.parent)
                    if errors:
                        raise ValueError("; ".join(dict.fromkeys(errors.values())))
                    backup = save_setup(path, config, original=original, validator=validate_config)
                    return f"Configuración guardada: {path}" + (f"\nRespaldo: {backup}" if backup else "")
                if action == "c":
                    raise SetupCancelled()
                if action == "1":
                    selected = prompt.select("Tipos a modificar", config["sections"], list(config["sections"]))
                    values = materials(prompt, config["sections"][selected[0]])
                    for name in selected:
                        config["sections"][name].update(values)
                elif action == "2":
                    edit_type(prompt, config)
                elif action == "3":
                    assign_group(prompt, config, catalog)
                elif action == "4":
                    edit_axes(prompt, config)
                elif action == "6":
                    config["diagram_prefix"] = prompt.required("Prefijo", config.get("diagram_prefix", "COL_"))
                elif action == "5":
                    policy = config["analysis"]
                    policy["fiber_size_cm"] = prompt.number("Tamaño de fibra (cm)", policy["fiber_size_cm"], positive=True)
                    policy["surface_tolerance"] = prompt.number("Tolerancia relativa", policy["surface_tolerance"], positive=True)
            except (ValueError, TypeError, KeyError) as exc:
                prompt.write(str(exc))
    except (SetupCancelled, KeyboardInterrupt, EOFError):
        return "Operación cancelada. No se guardaron cambios."
