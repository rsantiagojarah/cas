"""Flujo completo con CAD/CSV sintéticos, lotes y reporte Word sin aplicaciones reales."""

import copy
import hashlib
import json
from pathlib import Path
import pandas as pd
import pytest
from docx import Document
from axis.data.plate_example import create_example
from axis.data.plate_config import read_config
from axis.data.plate_forces import read_forces
from axis.data.cad_sections import import_section
from axis.application.plate_sections import build_sections
from axis.application.plate_design import design_plates
from axis.application.plate_workflow import run_workflow, regenerate_report


@pytest.fixture
def example(tmp_path):
    path = create_example(tmp_path / "example")
    config, base = read_config(path)
    forces, meta = read_forces(config["source"], base)
    return path, config, base, forces, meta


def test_complete_workflow_saves_the_checked_result_and_word_without_changing_sources(example, monkeypatch):
    path, config, base, _, _ = example
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in base.iterdir() if p.is_file()}
    result_path = run_workflow(path)
    data = json.loads(result_path.read_text(encoding="utf-8"))
    assert data["state"] == "CUMPLE"
    stories = data["walls"][0]["stories"]
    assert [f["name"] for f in stories] == ["Story 1", "Azotea"]
    assert [len(f["cases"]) for f in stories] == [4, 4]
    for story in stories:
        for case in story["cases"]:
            assert case["raw_force"]["P"] < 0
            assert case["c_nominal"]["c_cm"] > 0
            assert case["neutral_at_demand"]["evaluated"]
    folder = result_path.parent
    for filename in ("controles.csv", "ejes_neutros.csv", "demandas_verificadas.csv", "section_1_nominal.csv", "section_1_ultimate.csv"):
        assert (folder / filename).stat().st_size > 100
    report = Document(folder / "reporte_placas.docx")
    text = "\n".join(p.text for p in report.paragraphs)
    assert "Story 1" in text and "Azotea" in text and "TABLA 9:" in text
    assert "Datos de la corrida" not in text and "ANEXO:" not in text
    assert len(report.inline_shapes) == 1
    assert before == {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in base.iterdir() if p.is_file()}

    def forbidden(*args, **kwargs):
        raise AssertionError("Regenerating a report must never query the source")

    monkeypatch.setattr("axis.application.plate_workflow.read_forces", forbidden)
    monkeypatch.setattr("axis.application.plate_workflow.import_section", forbidden)
    saved = result_path.read_bytes()
    regenerate_report(result_path)
    assert saved == result_path.read_bytes()


def test_batch_isolates_a_wall_with_unconfirmed_axes_and_does_not_skip_other_walls(example):
    _, config, base, forces, meta = example
    other = copy.deepcopy(config["walls"][0])
    other["pier"] = "MEX-2"
    other["axes"]["confirmed"] = False
    config["walls"].append(other)
    second = forces.copy()
    second["Pier"] = "MEX-2"
    bundles = build_sections(config, base, import_section)
    result = design_plates(config, pd.concat([forces, second]), meta, bundles)
    assert [w["state"] for w in result] == ["CUMPLE", "SIN VERIFICAR"]
    assert len(result[0]["stories"]) == len(result[1]["stories"]) == 2


def test_checking_drawn_steel_does_not_adopt_the_required_auto_design(example):
    _, config, base, forces, meta = example
    horizontal = config["sections"]["S1"]["checks"]["webs"][0]["horizontal"]
    horizontal.update(diameter_mm=4, spacing_cm=40)
    bundles = build_sections(config, base, import_section)
    result = design_plates(config, forces, meta, bundles)
    case = result[0]["stories"][0]["cases"][0]
    assert case["state"] == "NO CUMPLE"
    web = case["webs"][0]
    assert web["rho_h_adopted"] < web["rho_h_required"]
    assert horizontal == dict(diameter_mm=4, spacing_cm=40, layers=2)


def test_absent_top_results_and_uncorrelated_envelopes_never_pass(example):
    _, config, base, forces, meta = example
    forces = forces[forces["Location"] == "Bottom"].copy()
    forces["Step Type"] = "Max"
    bundles = build_sections(config, base, import_section)
    result = design_plates(config, forces, meta, bundles)
    assert result[0]["state"] == "SIN VERIFICAR"
    assert all(f["state"] == "SIN VERIFICAR" for f in result[0]["stories"])


def test_section_can_change_between_floors_and_raw_forces_are_not_merged(example):
    _, config, base, forces, meta = example
    config["sections"]["S2"] = copy.deepcopy(config["sections"]["S1"])
    config["sections"]["S2"]["fc"] = 280
    config["walls"][0]["stories"][1]["section"] = "S2"
    bundles = build_sections(config, base, import_section)
    result = design_plates(config, forces, meta, bundles)
    assert [f["section"] for f in result[0]["stories"]] == ["S1", "S2"]
    assert bundles["S1"]["engine"].p0 != bundles["S2"]["engine"].p0
    assert all(len(f["cases"]) == 4 for f in result[0]["stories"])
