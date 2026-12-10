"""Convención CAD, unidades y lectura ETABS sin conectar aplicaciones reales."""

import copy
import json
import math
from types import SimpleNamespace
import ezdxf
import pandas as pd
import pytest
from axis.data.plate_example import create_example
from axis.data.cad_sections import import_section
from axis.data.plate_forces import read_forces, convert_forces
from axis.sections.geometry import properties
from axis.application.plate_inputs import transform_force, physical_stories


@pytest.fixture
def cad(tmp_path):
    path = create_example(tmp_path / "example")
    config = json.loads(path.read_text(encoding="utf-8"))
    return path.parent, config["sections"]["S1"]


def test_cad_import_reads_actual_bar_diameters_and_asymmetric_outline(cad):
    folder, definition = cad
    section, source = import_section("S1", definition, folder)
    assert properties(section)["area_cm2"] == pytest.approx(3200)
    assert len(section.bars) == 26
    assert sum(b.role == "web_bars" for b in section.bars) == 8
    assert source["steel_cm2"] == pytest.approx(18 * math.pi * (1.5875 / 2) ** 2 + 8 * math.pi * (0.9525 / 2) ** 2)
    assert source["snapshot_sha256"] == import_section("S1", definition, folder)[1]["snapshot_sha256"]


def test_dxf_holes_subtract_concrete_instead_of_creating_positive_area(cad):
    folder, definition = cad
    drawing = ezdxf.readfile(folder / "placas.dxf")
    drawing.modelspace().add_lwpolyline(
        [(42, 8), (48, 8), (48, 12), (42, 12)], close=True, dxfattribs={"layer": definition["cad"]["layers"]["holes"]}
    )
    drawing.saveas(folder / "placas.dxf")
    assert properties(import_section("S1", definition, folder)[0])["area_cm2"] == pytest.approx(3176)


def test_open_contours_are_rejected_without_inventing_closure(cad):
    folder, definition = cad
    drawing = ezdxf.readfile(folder / "placas.dxf")
    drawing.modelspace().query("LWPOLYLINE")[0].closed = False
    drawing.saveas(folder / "placas.dxf")
    with pytest.raises(ValueError, match="abierta"):
        import_section("S1", definition, folder)


def test_rotated_scaled_blocks_and_mm_units_recover_the_same_section(cad):
    folder, definition = cad
    old = ezdxf.readfile(folder / "placas.dxf")
    new = ezdxf.new("R2010")
    for layer in definition["cad"]["layers"].values():
        new.layers.add(layer)
    block = new.blocks.new("DETAIL")
    for entity in old.modelspace():
        block.add_foreign_entity(entity, copy=True)
    new.modelspace().add_blockref("DETAIL", (10000, 20000), dxfattribs={"xscale": 10, "yscale": 10, "rotation": 30})
    new.saveas(folder / "block.dxf")
    definition = copy.deepcopy(definition)
    definition["cad"].update(path="block.dxf", units="mm", rotation_deg=30)
    section, _ = import_section("S1", definition, folder)
    assert properties(section)["area_cm2"] == pytest.approx(3200, rel=1e-8)
    assert len(section.bars) == 26


def test_unit_conversion_keeps_force_signs_and_moment_dimensions():
    raw = pd.DataFrame([dict(P=-98.0665, V2=9.80665, V3=-9.80665, T=9806.65, M2=-19613.3, M3=29419.95)])
    frame = convert_forces(raw, "kN", "mm")
    assert frame.iloc[0].to_dict() == pytest.approx(dict(P=-10, V2=1, V3=-1, T=1, M2=-2, M3=3))
    assert raw.iloc[0]["P"] == -98.0665


def test_axes_rotate_moments_and_shear_and_translate_all_three_moments():
    force = dict(P=-10, V2=2, V3=3, T=5, M2=7, M3=-4)
    actual = transform_force(force, dict(confirmed=True, rotation_deg=90, d2_m=0.2, d3_m=0.3))
    assert [actual[k] for k in ("P", "V2", "V3", "T", "M2", "M3")] == pytest.approx([-10, 3, -2, 5, -6, -10])
    assert force == dict(P=-10, V2=2, V3=3, T=5, M2=7, M3=-4)
    with pytest.raises(ValueError, match="Confirme"):
        transform_force(force, dict(confirmed=False))


def test_etabs_adapter_uses_current_units_and_read_only_calls(monkeypatch, tmp_path):
    from axis.data import etabs_connection, plate_capture

    sap = SimpleNamespace(
        GetModelIsLocked=lambda: True,
        GetPresentUnits=lambda: 6,
        GetModelFilename=lambda: "fake.edb",
        Story=SimpleNamespace(GetStories=lambda: [1, ["Roof"], [6], [3], [False], [None], [False], [0], 0]),
    )
    connections = []

    def connect(*, preserve_units=False):
        connections.append(preserve_units)
        return sap, None, None

    monkeypatch.setattr(etabs_connection, "conectar_con_etabs", connect)
    forces = pd.DataFrame([dict(P=-98.0665, V2=9.80665, V3=0, T=0, M2=0, M3=9.80665)])

    def table(name, **kwargs):
        assert kwargs["preserve_units"] is True
        assert name == "Pier Forces"
        return forces

    monkeypatch.setattr(plate_capture, "get_table", table)
    frame, meta = read_forces({"kind": "etabs"}, tmp_path)
    assert frame.iloc[0]["P"] == pytest.approx(-10)
    assert meta["stories"]["Roof"] == dict(height_cm=300, elevation_cm=600)
    assert meta["csi_units"] == 6
    assert connections == [True]


def test_physical_story_order_never_comes_from_digits_in_labels():
    floors = physical_stories(
        {"stories": [dict(name="Roof", height_cm=300, elevation_cm=600), dict(name="Story 99", height_cm=300, elevation_cm=300)]},
        {"kind": "csv"},
    )
    assert [f["name"] for f in floors] == ["Story 99", "Roof"]
