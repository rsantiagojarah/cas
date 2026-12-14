"""Asistente y comandos públicos con proyectos temporales y captura simulada."""
import json
from pathlib import Path
import pytest
from test_column_project import prepared
from axis.cli.columnas_shear_setup import run_shear_setup
from axis.cli.setup_prompts import SetupCancelled
from axis.data.column_project import read_inputs


class Prompt:
    def __init__(self):
        self.messages = []

    def write(self, value):
        self.messages.append(value)

    def choice(self, label, options, default=None):
        return "porticos" if "Sistema" in label else "design"

    def yes(self, label, default=False):
        return "otro grupo" not in label

    def select(self, label, options, defaults=None):
        return list(options)

    def number(self, label, default=None, **kwargs):
        if "d2 efectivo" in label:
            return 20
        if "d3 efectivo" in label:
            return 30
        if "longitudinal" in label:
            return 12.7
        if "Altura libre" in label:
            return 300
        return default


def test_assistant_saves_and_activates_all_selected_stories_and_columns(prepared, tmp_path):
    project, _ = prepared
    path = tmp_path / "cortante.json"
    message = run_shear_setup(project, path, prompt=Prompt())
    assert "activo" in message
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert len(saved["columns"]) == 2
    assert {row["unique_name"] for row in saved["columns"]} == {"C1", "C2"}
    assert saved["systems"] == {"X": "porticos", "Y": "porticos"}
    assert read_inputs(project)["shear"]["columns"] == saved["columns"]


def test_cancelled_assistant_never_writes_configuration(prepared, tmp_path):
    class Cancel(Prompt):
        def choice(self, *args, **kwargs):
            raise SetupCancelled()
    project, _ = prepared
    path = tmp_path / "cortante.json"
    assert "cancelada" in run_shear_setup(project, path, prompt=Cancel())
    assert not path.exists() and not (project / "elements/col_cortante.json").exists()


def test_import_flag_is_forwarded_without_changing_existing_arguments(prepared, monkeypatch):
    project, _ = prepared
    from axis.cli import columnas_etabs_import
    from axis.application import column_import
    recorded = {}
    monkeypatch.setattr(columnas_etabs_import, "_project", lambda: project)
    def fake(target, *args, **kwargs):
        recorded.update(project=target, args=args, **kwargs)
        return {"col_esfuerzos": 4}
    monkeypatch.setattr(column_import, "import_columns", fake)
    columnas_etabs_import.handle_columna_etabs_import(["7", "3", "--cortante"])
    assert recorded["include_shear"] is True and recorded["args"] == ("7", "3")


def test_manual_force_command_keeps_all_three_new_components(prepared, monkeypatch):
    project, _ = prepared
    from axis.cli import columnas_input
    monkeypatch.setattr(columnas_input, "_project", lambda: project)
    columnas_input.handle_columna_esfuerzos(["S1", "C1", "0", "U", "-", "-10", "1", "2", "-3", "4", ".01"])
    row = read_inputs(project)["col_esfuerzos"][-1]
    assert float(row["V2"]) == -3 and float(row["V3"]) == 4 and float(row["T"]) == .01


def test_cli_rejects_verification_without_a_transverse_configuration(prepared, monkeypatch):
    project, _ = prepared
    from axis.cli import columnas_shear
    from axis.core.exceptions import InvalidInput
    monkeypatch.setattr(columnas_shear, "_project", lambda: project)
    with pytest.raises(InvalidInput, match="Configure"):
        columnas_shear.handle_columna_cortante(["verificar"])
