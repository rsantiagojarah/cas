"""Catálogo de ETABS simulado: unidades, asignaciones y estado sin operaciones de escritura."""

from types import SimpleNamespace

import pytest

from axis.data.wall_setup_catalog import read_setup_catalog


class Named:
    def __init__(self, names):
        self.names = names

    def GetNameList(self):
        return len(self.names), list(self.names), 0


class Piers(Named):
    def GetSectionProperties(self, name):
        return (1, ["Story1"], [0], [1], [0], [1.2], [0.25], [1.2], [0.25], ["C"],
                [0], [0], [0], [0], [0], [3], 0)


def model():
    stories = SimpleNamespace(GetStories=lambda: (1, ["Story1"], [3], [3], False, [0], [0], [0], 0))
    return SimpleNamespace(
        GetPresentUnits=lambda: 12, GetModelFilename=lambda: "simulado.EDB", GetModelIsLocked=lambda: True,
        Story=stories, PierLabel=Piers(["MEX-1"]), RespCombo=Named(["U1", "U2"]), LoadCases=Named(["Dead", "CM"]),
    )


def test_catalog_reads_definitions_without_changing_units_state_or_display_selection():
    # El doble no expone Set*, RunAnalysis, Save ni selección de tablas: cualquier uso fallaría.
    result = read_setup_catalog(model())
    assert result["stories"] == {"Story1": {"height_cm": 300, "elevation_cm": 300}}
    assert result["piers"] == {"MEX-1": {"Story1": {"dimensions_cm": [120, 25]}}}
    assert result["combinations"] == ["U1", "U2"]
    assert result["order"] == ["Story1"]


def test_catalog_converts_dimensions_from_the_models_current_units():
    sap = model()
    sap.GetPresentUnits = lambda: 14
    result = read_setup_catalog(sap)
    assert result["stories"]["Story1"]["height_cm"] == 3
    assert result["piers"]["MEX-1"]["Story1"]["dimensions_cm"] == [1.2, 0.25]


def test_incomplete_pier_properties_are_not_replaced_with_all_building_stories():
    sap = model()
    sap.PierLabel.GetSectionProperties = lambda name: (0, 1)
    with pytest.raises(ValueError, match="pisos del pier"):
        read_setup_catalog(sap)


def test_catalog_rejects_model_state_changes_during_read():
    sap = model()
    locks = iter([True, False])
    sap.GetModelIsLocked = lambda: next(locks)
    with pytest.raises(ValueError, match="estado del modelo"):
        read_setup_catalog(sap)
