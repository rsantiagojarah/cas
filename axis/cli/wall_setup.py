"""Asistente y editor de muros; preguntas y resumen separados de cálculos y persistencia."""

from pathlib import Path

from axis.application.wall_setup import new_setup, validate_setup
from axis.cli.wall_prompts import SetupCancelled, SetupPrompt
from axis.cli.wall_setup_assignments import assign_types, choose_walls, edit_axes, show_summary
from axis.cli.wall_setup_sections import edit_materials, edit_types, initial_types, materials
from axis.cli.wall_setup_settings import configured_catalog, configure_factors, manual_catalog, select_combinations
from axis.data.wall_setup_store import load_setup, save_setup


def read_catalog(prompt, catalog_reader=None):
    if catalog_reader is None:
        from axis.data.wall_setup_catalog import read_setup_catalog

        catalog_reader = read_setup_catalog
    options = {"1": "Leer definiciones del ETABS abierto", "2": "Ingresar nombres y alturas manualmente"}
    while True:
        mode = prompt.choice("Origen del catálogo", options)
        if mode == "2":
            return manual_catalog(prompt)
        try:
            catalog = catalog_reader()
            prompt.write("Modelo: " + catalog.get("model", "ETABS"))
            return catalog
        except Exception as exc:
            prompt.write(f"No se pudo leer ETABS: {exc}. Reintente, elija datos manuales o /cancelar.")


def prepare_new(prompt, catalog_reader=None):
    config = new_setup()
    config["title"] = prompt.required("Título del proyecto", config["title"])
    catalog = read_catalog(prompt, catalog_reader)
    select_combinations(prompt, config, catalog)
    common = materials(prompt)
    initial_types(prompt, config, common, catalog)
    choose_walls(prompt, config, catalog)
    configure_factors(prompt, config, config["walls"])
    while prompt.yes("Asignar otro tipo a un grupo de muros o pisos"):
        assign_types(prompt, config)
    if prompt.yes("Definir ahora la correspondencia de ejes CAD–ETABS"):
        edit_axes(prompt, config)
    return config, catalog


def run_setup(path, *, edit=False, prompt=None, catalog_reader=None):
    prompt = prompt or SetupPrompt()
    path = Path(path).resolve()
    if not edit and path.exists():
        raise ValueError("La configuración ya existe; use cas muros editar para modificarla.")
    prompt.write("Asistente de muros. Enter conserva el valor mostrado; /cancelar sale sin guardar.")
    try:
        if edit:
            config, original = load_setup(path)
            catalog = configured_catalog(config)
        else:
            config, catalog = prepare_new(prompt, catalog_reader)
            original = None
        options = {"0": "Guardar configuración", "1": "Materiales por tipos", "2": "Combinaciones y factores",
                   "3": "Editar o añadir tipos CAD", "4": "Asignar tipos por muros y pisos", "5": "Ejes CAD–ETABS",
                   "6": "Leer catálogo y seleccionar muros/pisos", "7": "Título y carpeta de resultados", "c": "Cancelar"}
        while True:
            show_summary(prompt, config)
            action = prompt.choice("Qué desea modificar", options, "0")
            if action == "c":
                raise SetupCancelled()
            try:
                if action == "0":
                    validate_setup(config, path.parent)
                    backup = save_setup(path, config, original=original)
                    return f"Configuración guardada: {path}" + (f"\nRespaldo anterior: {backup}" if backup else "")
                if action == "1":
                    edit_materials(prompt, config)
                elif action == "2":
                    select_combinations(prompt, config, catalog)
                    configure_factors(prompt, config)
                elif action == "3":
                    edit_types(prompt, config)
                elif action == "4":
                    assign_types(prompt, config)
                elif action == "5":
                    edit_axes(prompt, config)
                elif action == "6":
                    catalog = read_catalog(prompt, catalog_reader)
                    choose_walls(prompt, config, catalog)
                elif action == "7":
                    config["title"] = prompt.required("Título", config.get("title"))
                    config["output"] = prompt.required("Carpeta de resultados", config.get("output", "results/muros"))
            except (ValueError, KeyError, TypeError) as exc:
                prompt.write(f"Revise los datos: {exc}")
    except (SetupCancelled, EOFError, KeyboardInterrupt):
        return "Operación cancelada. No se guardaron cambios."
