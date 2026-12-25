"""La captura de placas conserva las unidades incluso al crear la conexión COM."""

import sys
from types import ModuleType, SimpleNamespace
import pandas as pd
import pytest
from axis.data import etabs_connection, etabs_table_reader
from axis.data.plate_stories import read_story_metadata


@pytest.fixture
def fake_connection(monkeypatch):
    changes = []
    sap = SimpleNamespace(GetPresentUnits=lambda: 1, SetPresentUnits=changes.append)
    helper = SimpleNamespace(GetObject=lambda name: SimpleNamespace(SapModel=sap))
    helper.QueryInterface = lambda interface: helper
    com = ModuleType("comtypes")
    com.client = SimpleNamespace(CreateObject=lambda name: helper)
    com.gen = ModuleType("comtypes.gen")
    api = ModuleType("comtypes.gen.ETABSv1")
    api.cHelper = object()
    com.gen.ETABSv1 = api
    for name, module in (("comtypes", com), ("comtypes.gen", com.gen), ("comtypes.gen.ETABSv1", api)):
        monkeypatch.setitem(sys.modules, name, module)
    monkeypatch.setattr(etabs_connection, "comtypes", com, raising=False)
    monkeypatch.setattr(etabs_connection, "pythoncom", SimpleNamespace(CoInitialize=lambda: None), raising=False)
    monkeypatch.setattr(etabs_connection, "ETABS_AVAILABLE", True)
    monkeypatch.setattr(etabs_connection, "_cached_connection", None)
    return sap, changes


def test_first_read_only_connection_does_not_change_units(fake_connection):
    sap, changes = fake_connection
    assert etabs_connection.conectar_con_etabs(preserve_units=True)[0] is sap
    assert changes == []
    assert etabs_connection.conectar_con_etabs(preserve_units=True)[0] is sap
    assert changes == []


def test_legacy_connection_retains_its_unit_contract(fake_connection):
    sap, changes = fake_connection
    assert etabs_connection.conectar_con_etabs()[0] is sap
    assert changes == [12]


def test_read_only_connection_does_not_replace_the_legacy_initialization(fake_connection):
    sap, changes = fake_connection
    etabs_connection.conectar_con_etabs(preserve_units=True)
    assert etabs_connection._cached_connection is None
    assert etabs_connection.conectar_con_etabs()[0] is sap
    assert changes == [12]


def test_table_reader_propagates_read_only_connection(monkeypatch):
    sap = SimpleNamespace(DatabaseTables=SimpleNamespace(GetTableForDisplayArray=lambda *a, **k: [[], 1, ["P"], 1, ["-10"], 0]))

    def connect(*, preserve_units=False):
        assert preserve_units is True
        return sap, None, None

    monkeypatch.setattr(etabs_table_reader, "conectar_con_etabs", connect)
    monkeypatch.setattr(etabs_table_reader, "verificar_etabs_disponible", lambda: True)
    frame = etabs_table_reader.get_table("Pier Forces", log=False, use_cache=False, preserve_units=True)
    pd.testing.assert_frame_equal(frame, pd.DataFrame({"P": ["-10"]}))


def test_real_etabs_story_layout_includes_base_beyond_reported_story_count():
    rows = [
        3,
        ("Base", "Story1", "Story2", "Story3"),
        (0, 137.7952755905512, 244.0944881889764, 350.3937007874016),
        (0, 137.7952755905512, 106.29921259842521, 106.29921259842521),
        (),
        (),
        (),
        (),
        0,
    ]
    stories = read_story_metadata(SimpleNamespace(Story=SimpleNamespace(GetStories=lambda: rows)), 0.0254)
    assert stories["Story1"]["height_cm"] == pytest.approx(350)
    assert stories["Story2"]["elevation_cm"] == pytest.approx(620)
    assert stories["Story3"]["elevation_cm"] == pytest.approx(890)


@pytest.mark.parametrize(
    "rows",
    [
        [1, ["Roof"], [6], [3], (), (), (), (), 1],
        [2, ["Roof"], [6], [3], (), (), (), (), 0],
        [1, ["Roof"], [float("nan")], [3], (), (), (), (), 0],
    ],
)
def test_invalid_native_story_data_never_becomes_a_complete_snapshot(rows):
    with pytest.raises(ValueError):
        read_story_metadata(SimpleNamespace(Story=SimpleNamespace(GetStories=lambda: rows)), 1)
