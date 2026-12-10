"""Selección explícita de combinaciones; ni errores ni selecciones vacías se ocultan."""

from types import SimpleNamespace
import pandas as pd
import pytest
from axis.data import plate_capture


class Database:
    def __init__(self):
        self.cases = ["SPX", "Dead"]
        self.combinations = []

    def GetLoadCasesSelectedForDisplay(self):
        return len(self.cases), self.cases, 0

    def GetLoadCombinationsSelectedForDisplay(self):
        return (len(self.combinations), self.combinations, 0) if self.combinations else (0, [None] * 9, 1)

    def SetLoadCasesSelectedForDisplay(self, names):
        self.cases = list(names)
        return self.cases, 0

    def SetLoadCombinationsSelectedForDisplay(self, names):
        self.combinations = list(names)
        return self.combinations, 0


def test_configured_combinations_are_read_and_original_display_is_restored(monkeypatch):
    database = Database()
    forces = pd.DataFrame({"StepType": ["Max", "Min"], "P": [-1, -2]})

    def read(name, **kwargs):
        assert database.cases == []
        assert database.combinations == ["U1", "U2"]
        assert kwargs["preserve_units"] is True
        return forces

    monkeypatch.setattr(plate_capture, "get_table", read)
    frame, meta = plate_capture.capture_pier_table(SimpleNamespace(DatabaseTables=database), ["U1", "U2"])
    assert frame is forces
    assert meta["restored"] is True
    assert database.cases == ["SPX", "Dead"]
    assert database.combinations == []


def test_selection_restores_on_read_failure(monkeypatch):
    database = Database()

    def read(*args, **kwargs):
        raise ValueError("read failure")

    monkeypatch.setattr(plate_capture, "get_table", read)
    with pytest.raises(ValueError, match="read failure"):
        plate_capture.capture_pier_table(SimpleNamespace(DatabaseTables=database), ["U1"])
    assert database.cases == ["SPX", "Dead"]
    assert database.combinations == []


def test_incomplete_selection_and_restoration_failure_never_pass(monkeypatch):
    database = Database()
    database.SetLoadCombinationsSelectedForDisplay = lambda names: (names, 1)
    with pytest.raises(ValueError, match="restaurar"):
        plate_capture.capture_pier_table(SimpleNamespace(DatabaseTables=database), ["U1"])
    assert database.cases == ["SPX", "Dead"]


def test_contact_cases_are_captured_separately_and_display_is_restored(monkeypatch):
    database = Database()

    def read(name, **kwargs):
        assert database.cases == ["Dead", "CM"]
        assert database.combinations == []
        assert kwargs["preserve_units"] is True
        return pd.DataFrame({"OutputCase": ["Dead", "CM"], "P": [-1, -2]})

    monkeypatch.setattr(plate_capture, "get_table", read)
    frame, meta = plate_capture.capture_pier_table(SimpleNamespace(DatabaseTables=database), [], cases=["Dead", "CM"])
    assert len(frame) == 2 and meta["requested_cases"] == ["Dead", "CM"]
    assert database.cases == ["SPX", "Dead"] and database.combinations == []
