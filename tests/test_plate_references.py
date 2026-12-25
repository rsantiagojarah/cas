"""La referencia automática proviene de lecturas CSI, con unidades y asignaciones."""

import math
from types import SimpleNamespace
import pandas as pd
import pytest
from axis.data import plate_references


def fake_sap(monkeypatch, *, extra=False):
    polygon_key = "Section Designer Shapes - Concrete Polygon"
    bars_key = "Section Designer Shapes - Reinforcing - Single Bar"
    overwrite = "Shear Wall Pier Design Overwrites - ACI 318-14"
    polygon = [(0, 0), (1000, 0), (1000, 250), (0, 250)]
    rows = {
        polygon_key: [dict(SectionType="Pier", SectionName="SD", ShapeName="Concrete", X=x, Y=y, Reinforcing="No") for x, y in polygon],
        bars_key: [dict(SectionType="Pier", SectionName="SD", ShapeName="B1", XCenter=50, YCenter=50, Area=math.pi * 20**2 / 4)],
    }
    if extra:
        rows["Section Designer Shapes - Concrete Rectangle"] = [dict(SectionType="Pier", SectionName="SD")]
    keys = [overwrite, *rows]

    def edit(key, **kwargs):
        fields = list(rows[key][0])
        return [1, fields, len(rows[key]), [str(r[k]) for r in rows[key] for k in fields], 0]

    values = [1, ["Story1"], [35], [1], [0], [1000], [250], [1000], [250], ["C210"], [1200], [2400], [0], [1200], [2400], [3000], 0]
    database = SimpleNamespace(
        GetAllTables=lambda: [len(keys), keys, keys, [0] * len(keys), [False] * len(keys), 0], GetTableForEditingArray=edit
    )
    sap = SimpleNamespace(
        GetModelFilename=lambda: "actual.edb", DatabaseTables=database, PierLabel=SimpleNamespace(GetSectionProperties=lambda pier: values)
    )

    def table(key, **kwargs):
        assert kwargs["preserve_units"] is True
        return pd.DataFrame([dict(Story="Story1", Pier="MEX-1", PierSecBot="SD", PierSecTop="SD")])

    monkeypatch.setattr(plate_references, "get_table", table)
    return sap


def test_native_reference_keeps_top_bottom_assignments_and_converts_units(monkeypatch):
    result = plate_references.read_reference_snapshot(fake_sap(monkeypatch), ["MEX-1"], 0.001)
    story = result["piers"]["MEX-1"]["stories"]["Story1"]
    assert result["model"] == "actual.edb"
    assert story["axis_angle_deg"] == 35
    assert story["Bottom"] == pytest.approx([1.2, 2.4, 0])
    assert story["Top"] == pytest.approx([1.2, 2.4, 3])
    assert story["sections"] == dict(Top="SD", Bottom="SD")
    assert result["sections"]["SD"]["polygon_cm"][2] == pytest.approx([100, 25])
    assert result["sections"]["SD"]["bars_cm"][0] == pytest.approx([5, 5, 2])


def test_unsupported_sd_shapes_do_not_become_a_verified_reference(monkeypatch):
    result = plate_references.read_reference_snapshot(fake_sap(monkeypatch, extra=True), ["MEX-1"], 0.001)
    assert "error" in result["sections"]["SD"]
