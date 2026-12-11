"""Configuración guiada de columnas, capas y asignaciones sin redactar JSON."""
import json
import pytest
from axis.cli.setup_prompts import SetupPrompt
from axis.cli.columnas_cad_setup import run_setup
from axis.data.column_project import publish, encode_csv
from axis.data.column_cad_config import read_config


def prompt(answers):
    iterator = iter(answers)
    messages = []

    def read(question):
        messages.append(question)
        try:
            return next(iterator)
        except StopIteration:
            raise AssertionError("Falta respuesta: " + question)

    return SetupPrompt(read, messages.append)


def test_assistant_writes_one_cad_with_two_types_for_groups_of_columns_and_stories(tmp_path):
    project = tmp_path / "project"
    publish(project, {"elements/col_esfuerzos.csv": encode_csv([
        dict(Story=story, Unique_Name=name) for story, name in (("S1", "1"), ("S2", "2"), ("S2", "3"))])})
    answers = ["", "", "", "detalles.dxf", "", "C1,C2"]
    answers += ["", "", "", "n"] * 2
    answers += ["", "", "1", "s", "2", "", "2", "n", "s", "", "", "", "", "s", "0"]
    path = tmp_path / "columnas.json"
    output = run_setup(project, path, prompt=prompt(answers))
    config, _ = read_config(path)
    assert "guardada" in output
    assert {s["cad"]["path"] for s in config["sections"].values()} == {"detalles.dxf"}
    assert [row["section"] for row in config["columns"]] == ["C1", "C2", "C2"]
    assert all(row["axes"]["confirmed"] is True for row in config["columns"])
    assert config["sections"]["C2"]["cad"]["layers"]["bars"] == "CAS_BARS_C2"
    assert all("checks" not in s for s in config["sections"].values())


def test_editor_can_change_a_type_and_invalidates_only_its_confirmed_reference(tmp_path):
    from axis.data.column_cad_config import template
    config = template()
    config["columns"] = [{"unique_name": "1", "section": "C1", "axes": {"confirmed": True, "rotation_deg": 0, "d2_m": 0, "d3_m": 0}}]
    path = tmp_path / "columnas.json"
    original = json.dumps(config).encode()
    path.write_bytes(original)
    output = run_setup(tmp_path / "project", path, edit=True, prompt=prompt(["2", "1", "otro.dxf", "", "", "n", "0"]))
    edited, _ = read_config(path)
    assert edited["columns"][0]["axes"]["confirmed"] is False
    assert "Respaldo" in output and next(tmp_path.glob("*.bak-*")).read_bytes() == original


def test_cancelled_assistant_preserves_configuration_without_partial_writes(tmp_path):
    path = tmp_path / "columnas.json"
    assert "cancelada" in run_setup(tmp_path / "project", path, prompt=prompt(["/cancelar"]))
    assert not path.exists()


def test_template_cli_and_help_are_available_without_loading_the_model(tmp_path, monkeypatch):
    from axis.cli.cli import parse_and_execute
    path = tmp_path / "columnas.json"
    output = parse_and_execute(["cas", "columna", "iniciar", str(path), "--plantilla"])
    assert "Plantilla" in output and read_config(path)[0]["version"] == 1
    assert "columna superficies" in parse_and_execute(["cas", "help", "columna"])
