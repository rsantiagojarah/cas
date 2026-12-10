"""Tipos independientes en una lámina CAD, nombres libres y reutilización por pisos."""

import copy
import json
from pathlib import Path
import ezdxf
import pytest
from axis.application.plate_sections import build_sections
from axis.application.plate_workflow import run_workflow
from axis.cli.plate_commands import handle_plates
from axis.data.cad_layers import selection_conflicts
from axis.data.cad_sections import import_section
from axis.data.plate_config import read_config
from axis.data.plate_example import create_example, write_template
from axis.sections.geometry import properties


@pytest.fixture
def details(tmp_path):
    path = create_example(tmp_path / "details", multiple_types=True)
    config, base = read_config(path)
    return path, config, base


def test_one_dxf_keeps_each_types_actual_bars_and_outline_separate(details):
    _, config, base = details
    first, source = import_section("S1", config["sections"]["S1"], base)
    second, other = import_section("S2", config["sections"]["S2"], base)
    assert source["path"] == other["path"]
    assert properties(first)["area_cm2"] == properties(second)["area_cm2"] == pytest.approx(3200)
    assert len(first.bars) == len(second.bars) == 26
    assert {b.diameter for b in first.bars if b.role == "bars"} == {1.5875}
    assert {b.diameter for b in second.bars if b.role == "bars"} == {1.27}
    assert source["steel_cm2"] > other["steel_cm2"]
    assert set(e["handle"] for e in source["entities"]).isdisjoint(e["handle"] for e in other["entities"])
    assert other["origin_cad"][0] - source["origin_cad"][0] == pytest.approx(200)
    assert first.regions == second.regions
    assert source["snapshot_sha256"] != other["snapshot_sha256"]


def test_file_section_and_layer_names_are_free_and_layers_ignore_case(details):
    _, config, base = details
    drawing = ezdxf.readfile(base / "placas.dxf")
    definition = copy.deepcopy(config["sections"]["S1"])
    replacement = {old: f"Detalle A {role}" for role, old in definition["cad"]["layers"].items()}
    for name in replacement.values():
        drawing.layers.add(name)
    for entity in drawing.modelspace():
        if entity.dxf.layer in replacement:
            entity.dxf.layer = replacement[entity.dxf.layer]
    filename = "Detalles edificio A.dxf"
    drawing.saveas(base / filename)
    definition["cad"].update(path=filename, layers={role: replacement[old].lower() for role, old in definition["cad"]["layers"].items()})
    section, source = import_section("Tipo A", definition, base)
    assert section.name == "Tipo A" and len(section.bars) == 26
    assert Path(source["path"]).name == filename
    assert source["steel_cm2"] == pytest.approx(properties(section)["steel_cm2"])
    assert all("CAS_REFERENCE" != entity["layer"] for entity in source["entities"])


def test_partial_layer_overlap_identifies_both_types_and_preserves_other_types(details):
    _, config, base = details
    sections = config["sections"]
    sections["S2"]["cad"]["layers"]["bars"] = sections["S1"]["cad"]["layers"]["bars"].lower()
    sections["S3"] = copy.deepcopy(sections["S1"])
    sections["S3"]["cad"]["path"] = "separate.dxf"
    calls = []

    def importer(name, definition, folder):
        calls.append(name)
        raise ValueError("Separate source still reached")

    bundles = build_sections(config, base, importer)
    assert calls == ["S3"]
    assert all("S1 y S2" in bundles[name]["error"] for name in ("S1", "S2"))
    assert "Separate source" in bundles["S3"]["error"]


def test_same_detail_can_be_reused_with_different_materials_and_path_spellings(details):
    _, config, base = details
    sections = config["sections"]
    sections["S2"] = copy.deepcopy(sections["S1"])
    sections["S2"]["fc"] = 280
    sections["S2"]["cad"]["path"] = str(base / "placas.dxf")
    sections["S2"]["cad"]["layers"] = {role: layer.lower() for role, layer in sections["S2"]["cad"]["layers"].items()}
    assert selection_conflicts(sections, base) == {}


def test_individual_files_remain_supported(details):
    _, config, base = details
    target = base / "another name.dxf"
    target.write_bytes((base / "placas.dxf").read_bytes())
    config["sections"]["S2"]["cad"]["path"] = target.name
    assert selection_conflicts(config["sections"], base) == {}
    section, source = import_section("S2", config["sections"]["S2"], base)
    assert len(section.bars) == 26 and source["path"] == str(target)


@pytest.mark.parametrize("invalid", ["", None, 42, "CAS_CONCRETE_S1"])
def test_invalid_or_ambiguous_layer_names_never_enter_the_calculation(details, invalid):
    _, config, base = details
    definition = config["sections"]["S1"]
    definition["cad"]["layers"]["bars"] = invalid
    with pytest.raises(ValueError, match="capa"):
        import_section("S1", definition, base)


def test_template_and_cli_example_use_one_file_with_two_explicit_type_assignments(tmp_path):
    template = write_template(tmp_path / "template.json")
    config, _ = read_config(template)
    assert {section["cad"]["path"] for section in config["sections"].values()} == {"placas.dxf"}
    assert [floor["section"] for floor in config["walls"][0]["stories"]] == ["S1", "S2"]
    assert config["walls"][0]["axes"]["confirmed"] is False
    folder = tmp_path / "example"
    handle_plates(["ejemplo", str(folder)])
    created, base = read_config(folder / "placas.json")
    assert set(created["sections"]) == {"S1", "S2"}
    assert len(list(base.glob("*.dxf"))) == 1
    assert selection_conflicts(created["sections"], base) == {}


def test_complete_multitype_workflow_checks_each_floor_without_changing_the_drawing(details):
    path, _, base = details
    before = (base / "placas.dxf").read_bytes()
    result_path = run_workflow(path)
    data = json.loads(result_path.read_text(encoding="utf-8"))
    assert data["state"] == "CUMPLE"
    assert set(data["sections"]) == {"S1", "S2"}
    assert [floor["section"] for floor in data["walls"][0]["stories"]] == ["S1", "S2"]
    assert all(len(floor["cases"]) == 4 for floor in data["walls"][0]["stories"])
    assert data["sections"]["S1"]["cad"]["steel_cm2"] > data["sections"]["S2"]["cad"]["steel_cm2"]
    assert (base / "placas.dxf").read_bytes() == before
    assert (result_path.parent / "section_2_interaction.png").is_file()
