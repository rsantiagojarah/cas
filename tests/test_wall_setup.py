"""Asistente y edición por lotes usando entradas de terminal simuladas y archivos temporales."""

import copy
import json

import pandas as pd
import pytest

from axis.application.plate_predimension import predimension_plates
from axis.cli.wall_prompts import SetupPrompt
from axis.cli.wall_setup import run_setup
from axis.data.plate_config import read_config
from axis.data.plate_example import write_template


def scripted(answers):
    iterator, messages = iter(answers), []

    def read(question):
        messages.append(question)
        try:
            return next(iterator)
        except StopIteration:
            raise AssertionError(f"Falta respuesta para: {question}")

    return SetupPrompt(read, messages.append), messages


@pytest.fixture
def catalog():
    stories = {f"Story{i}": {"height_cm": 300, "elevation_cm": i * 300} for i in (1, 2, 3)}
    floors = {name: {"dimensions_cm": [120, 25]} for name in stories}
    return {"model": "simulado.EDB", "stories": stories, "order": list(stories),
            "piers": {"MEX-1": copy.deepcopy(floors), "MEY-1": copy.deepcopy(floors)},
            "combinations": ["G", "EX", "EY"], "cases": ["Dead", "CM"]}


def test_assistant_creates_two_types_and_assigns_them_in_batches_without_touching_the_catalog(tmp_path, catalog):
    before = copy.deepcopy(catalog)
    answers = ["", "1", "", "", "", "", "", "detalles.dxf", "", "S1,S2"]
    answers += ["", "", "", "n", "", "", "", ""] * 2
    answers += ["", "7", "3", "1", "2", "3", "s", "", "2-3", "2", "n", "n", "0"]
    prompt, messages = scripted(answers)
    path = tmp_path / "muros.json"
    result = run_setup(path, prompt=prompt, catalog_reader=lambda: catalog)
    config, _ = read_config(path)
    assert "guardada" in result and catalog == before
    assert set(config["sections"]) == {"S1", "S2"}
    assert {s["cad"]["path"] for s in config["sections"].values()} == {"detalles.dxf"}
    assert "horizontal" not in config["sections"]["S1"]["checks"]["webs"][0]
    for wall in config["walls"]:
        assert [f["section"] for f in wall["stories"]] == ["S1", "S2", "S2"]
        assert wall["axes"]["confirmed"] is False
        assert wall["checks"]["R_by_combination"] == {"EX": 7, "EY": 3}
        assert wall["checks"]["capacity_combinations"] == ["EX", "EY"]
        assert wall["stories"][2]["elevation_cm"] == 900
    assert any("Ejes: pendientes" in message for message in messages)

    # La configuración se consume por el predimensionamiento existente, tras confirmar la referencia.
    for wall in config["walls"]:
        wall["axes"]["confirmed"] = True
    forces = pd.DataFrame([
        {"Story": name, "Pier": pier, "Output Case": "EX", "Location": "Bottom", "P": -10,
         "V2": 1, "V3": 0, "T": 0, "M2": 0, "M3": -10}
        for pier in catalog["piers"] for name in catalog["stories"]
    ])
    preliminary = predimension_plates(config, forces, {"kind": "etabs", "stories": catalog["stories"]})
    assert not preliminary["errors"]
    assert len(preliminary["rows"]) == 6
    assert all(row["signed_moment_tf_m"] == -10 and row["As"] > 0 for row in preliminary["rows"])


def test_editor_changes_only_selected_fields_and_backs_up_exact_original_bytes(tmp_path):
    path = write_template(tmp_path / "muros.json")
    config, _ = read_config(path)
    config["extension_del_usuario"] = {"dato": [1, 2]}
    config["walls"][0]["stories"][0]["checks"] = {"basement": True}
    path.write_text(json.dumps(config), encoding="utf-8")
    original = path.read_bytes()
    prompt, _ = scripted(["1", "2", "280", "", "", "4", "", "2", "1", "0"])
    run_setup(path, edit=True, prompt=prompt, catalog_reader=lambda: pytest.fail("El editor no debe conectar automáticamente"))
    edited, _ = read_config(path)
    expected = copy.deepcopy(config)
    expected["sections"]["S2"]["fc"] = 280
    expected["walls"][0]["stories"][1]["section"] = "S1"
    assert edited == expected
    backups = list(tmp_path.glob("muros.json.bak-*"))
    assert len(backups) == 1 and backups[0].read_bytes() == original


@pytest.mark.parametrize("cancel", ["/cancelar", "c"])
def test_cancelled_editor_preserves_file_and_creates_no_backup(tmp_path, cancel):
    path = write_template(tmp_path / "muros.json")
    before = path.read_bytes()
    prompt, _ = scripted(["1", "", "280", "", "", cancel])
    assert "cancelada" in run_setup(path, edit=True, prompt=prompt)
    assert path.read_bytes() == before
    assert not list(tmp_path.glob("*.bak-*"))


def test_cancelled_new_assistant_does_not_leave_a_partial_template(tmp_path):
    prompt, _ = scripted(["/cancelar"])
    path = tmp_path / "muros.json"
    assert "cancelada" in run_setup(path, prompt=prompt)
    assert not path.exists()


def test_editor_adds_a_type_with_its_own_layers_and_reuses_it_on_a_floor(tmp_path):
    path = write_template(tmp_path / "muros.json")
    answers = ["3", "+", "S3", "", "", "", "detalles.dxf", "", "", "n", "", "180", "20", "16",
               "4", "", "2", "3", "0"]
    prompt, _ = scripted(answers)
    run_setup(path, edit=True, prompt=prompt)
    config, _ = read_config(path)
    assert config["walls"][0]["stories"][1]["section"] == "S3"
    section = config["sections"]["S3"]
    assert section["checks"]["webs"][0]["length_cm"] == 180
    assert section["cad"]["layers"]["bars"] == "CAS_BARS_S3"
    assert section["cad"]["path"] == "detalles.dxf"


def test_existing_file_is_rejected_before_asking_or_connecting(tmp_path):
    path = write_template(tmp_path / "muros.json")
    with pytest.raises(ValueError, match="ya existe"):
        run_setup(path, prompt=SetupPrompt(lambda _: pytest.fail("No debe preguntar")))


@pytest.mark.parametrize("interruption", [EOFError, KeyboardInterrupt])
def test_interrupted_editor_never_saves_changes(tmp_path, interruption):
    path = write_template(tmp_path / "muros.json")
    before = path.read_bytes()

    def read(question):
        raise interruption()

    assert "cancelada" in run_setup(path, edit=True, prompt=SetupPrompt(read, lambda _: None))
    assert path.read_bytes() == before
