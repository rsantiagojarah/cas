"""Contratos de entrada, edición de ejes y guardado, sin aplicaciones reales."""

import copy
import json

import pytest

from axis.application.wall_setup import apply_factors
from axis.cli.wall_prompts import SetupPrompt
from axis.cli.wall_setup_assignments import edit_axes
from axis.cli.wall_setup_assignments import assign_types
from axis.cli.wall_setup_sections import configure_type
from axis.cli.wall_setup_settings import configure_factors
from axis.data.plate_config import read_config, validate_config
from axis.data.plate_example import template, write_template
from axis.data.wall_setup_store import load_setup, save_setup


def prompt(answers):
    values = iter(answers)
    return SetupPrompt(lambda _: next(values), lambda _: None)


def test_prompt_retries_invalid_numbers_ranges_and_boolean_answers():
    questions = prompt(["nan", "inf", "-1", "2,5", "0", "3-1", "1,3-4", "tal vez", "sí"])
    assert questions.number("dimensión", positive=True) == 2.5
    assert questions.select("pisos", ["A", "B", "C", "D"]) == ["A", "C", "D"]
    assert questions.yes("confirmar") is True
    assert prompt(["2"]).select("ejes", ["2", "3"]) == ["3"]


def test_manual_axes_require_explicit_confirmation_and_can_apply_to_one_floor():
    config = template()
    before = copy.deepcopy(config["walls"][0]["axes"])
    questions = prompt(["", "2", "90", "0,1", "-0,2", "n", "2"])
    edit_axes(questions, config)
    wall = config["walls"][0]
    assert wall["axes"] == before and "axes" not in wall["stories"][0]
    assert wall["stories"][1]["axes"] == {"mode": "manual", "rotation_deg": 90, "d2_m": 0.1,
                                         "d3_m": -0.2, "confirmed": False}


def test_axes_confirmed_for_a_group_replace_only_that_groups_floor_overrides():
    config = template()
    config["walls"][0]["stories"][0]["axes"] = {"mode": "global_cad"}
    edit_axes(prompt(["", "2", "0", "0", "0", "s", ""]), config)
    assert config["walls"][0]["axes"]["confirmed"] is True
    assert all("axes" not in floor for floor in config["walls"][0]["stories"])


def test_catalog_or_type_changes_do_not_silently_reconfirm_manual_axes():
    config = template()
    wall = config["walls"][0]
    old = copy.deepcopy(wall["axes"])
    apply_factors(config, [wall], 7, 3, 1, config["combinations"][1:2], config["combinations"][2:3])
    assert wall["axes"] == old and wall["axes"]["confirmed"] is False


def test_save_rejects_concurrent_changes_and_initial_overwrites(tmp_path):
    path = write_template(tmp_path / "muros.json")
    config, original = load_setup(path)
    other = dict(config, title="Editado por otra aplicación")
    path.write_text(json.dumps(other), encoding="utf-8")
    current = path.read_bytes()
    with pytest.raises(ValueError, match="otro proceso"):
        save_setup(path, config, original=original)
    with pytest.raises(FileExistsError):
        save_setup(path, config)
    assert path.read_bytes() == current
    assert not list(tmp_path.glob("*.bak-*"))


def test_failure_replacing_file_preserves_original_and_backup(tmp_path, monkeypatch):
    path = write_template(tmp_path / "muros.json")
    config, original = load_setup(path)
    config["title"] = "Modificado"

    def fail(*args):
        raise OSError("No se pudo reemplazar")

    monkeypatch.setattr("axis.data.wall_setup_store.os.replace", fail)
    with pytest.raises(OSError):
        save_setup(path, config, original=original)
    assert path.read_bytes() == original
    assert next(tmp_path.glob("*.bak-*")).read_bytes() == original
    assert not list(tmp_path.glob("*.tmp"))


def test_configuration_validation_remains_the_same_public_contract(tmp_path):
    config = template()
    assert validate_config(config) is config
    path = tmp_path / "muros.json"
    save_setup(path, config)
    assert read_config(path)[0] == config
    with pytest.raises(ValueError):
        validate_config(dict(config, version=99))


def test_switching_a_type_invalidates_only_the_affected_manual_reference():
    config = template(multiple_types=True)
    wall = config["walls"][0]
    wall["axes"]["confirmed"] = True
    assign_types(prompt(["", "2", "1"]), config)
    assert wall["stories"][1]["axes"]["confirmed"] is False
    assert "axes" not in wall["stories"][0] and wall["axes"]["confirmed"] is True


def test_changing_cad_rotation_invalidates_existing_confirmed_manual_axes():
    config = template()
    config["walls"][0]["axes"]["confirmed"] = True
    configure_type(prompt(["", "", "90", "n", "", "", "", ""]), config, "S1", {}, "placas.dxf", "cm")
    assert all(floor["axes"]["confirmed"] is False for floor in config["walls"][0]["stories"])


def test_direction_assignments_survive_editing_when_rx_and_ry_were_equal():
    config = template()
    wall = config["walls"][0]
    combos = config["combinations"]
    apply_factors(config, [wall], 7, 7, 1, [combos[1]], [combos[2]])
    configure_factors(prompt(["", "3", "", "", ""]), config, [wall])
    assert wall["checks"]["R_by_combination"] == {combos[1]: 7, combos[2]: 3}
    assert wall["checks"]["combination_directions"] == {combos[1]: "X", combos[2]: "Y"}


def test_failed_new_file_publication_leaves_no_partial_configuration(tmp_path, monkeypatch):
    def fail(*args):
        raise OSError("No se pudo crear el archivo")

    monkeypatch.setattr("axis.data.wall_setup_store.os.link", fail)
    path = tmp_path / "muros.json"
    with pytest.raises(OSError):
        save_setup(path, template())
    assert not path.exists()
    assert not list(tmp_path.iterdir())
