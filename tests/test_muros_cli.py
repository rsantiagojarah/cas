"""Nombre público del flujo de muros y compatibilidad, sin modelos ni cálculos reales."""

import json
import sys
from types import SimpleNamespace

import pytest

from axis.cli.cli import parse_and_execute
from axis.cli.repl import SLASH_COMMANDS
from axis.core.exceptions import FeatureUnavailable, InvalidInput


@pytest.mark.parametrize("command", ["muros", "placas"])
def test_muros_template_accepts_both_commands_and_a_free_filename(command, tmp_path):
    path = tmp_path / "muros.json"
    message = parse_and_execute(["cas", command, "iniciar", str(path)])
    config = json.loads(path.read_text(encoding="utf-8"))
    assert str(path) in message
    assert config["source"]["kind"] == "etabs"
    assert config["walls"][0]["checks"]["reinforcement_mode"] == "design"
    assert not config["walls"][0]["axes"]["confirmed"]


@pytest.mark.parametrize("command", ["muros", "placas"])
@pytest.mark.parametrize("action,stage", [("predimensionar", "predimension"), ("verificar", "verify"), ("reporte", None)])
def test_muros_routes_to_the_same_workflow_without_changing_inputs(command, action, stage, tmp_path, monkeypatch):
    calls = []
    result = tmp_path / "results.json"

    def run(path, selected_stage):
        calls.append((path, selected_stage))
        return result

    def report(path):
        calls.append((path, None))
        return tmp_path / "reporte_placas.docx"

    monkeypatch.setitem(sys.modules, "axis.application.plate_workflow", SimpleNamespace(run_workflow=run, regenerate_report=report))
    argument = str(result if stage is None else tmp_path / "muros.json")
    message = parse_and_execute(["cas", command, action, argument])
    assert calls == [(argument, stage)]
    assert "Reporte" in message


def test_muros_is_the_name_presented_in_help_and_the_interactive_menu():
    assert parse_and_execute(["cas", "muros", "help"]) == parse_and_execute(["cas", "placas", "help"])
    assert "cas muros verificar" in parse_and_execute(["cas", "muros", "help"])
    assert "cas muros" in parse_and_execute(["cas", "help", "muros"])
    assert "muros help" in parse_and_execute(["cas", "help"])
    assert any(command == "muros " for command, _, _ in SLASH_COMMANDS)
    assert all(command != "placas " for command, _, _ in SLASH_COMMANDS)


@pytest.mark.parametrize("command", ["muros", "placas"])
def test_both_names_preserve_the_existing_optional_feature_gate(command, monkeypatch):
    monkeypatch.setenv("CAS_DISABLED_FEATURES", "placas")
    with pytest.raises(FeatureUnavailable):
        parse_and_execute(["cas", command, "help"])


@pytest.mark.parametrize("action", ["iniciar", "editar"])
@pytest.mark.parametrize("force", [False, True])
def test_terminal_and_forced_assistant_route_to_the_same_editor(action, force, monkeypatch):
    calls = []

    def wizard(path, *, edit):
        calls.append((path, edit))
        return "Asistente abierto"

    monkeypatch.setattr(sys.stdin, "isatty", lambda: not force)
    monkeypatch.setitem(sys.modules, "axis.cli.wall_setup", SimpleNamespace(run_setup=wizard))
    arguments = ["cas", "muros", action, "muros.json"] + (["--asistente"] if force else [])
    assert parse_and_execute(arguments) == "Asistente abierto"
    assert calls == [("muros.json", action == "editar")]


def test_explicit_template_does_not_open_a_wizard_even_in_a_terminal(tmp_path, monkeypatch):
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    path = tmp_path / "muros.json"
    assert "Plantilla creada" in parse_and_execute(["cas", "muros", "iniciar", str(path), "--plantilla"])
    assert path.is_file()


@pytest.mark.parametrize("arguments", [
    ["editar", "muros.json"], ["editar", "muros.json", "--plantilla"], ["verificar", "muros.json", "--asistente"],
])
def test_invalid_options_and_editor_without_input_fail_before_reading_models(arguments, monkeypatch):
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    with pytest.raises(InvalidInput):
        parse_and_execute(["cas", "muros", *arguments])
