"""Las regresiones nunca acceden a una sesión COM real; los adaptadores usan dobles."""

import importlib.abc
import sys
import pytest


class OfflineCom(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0] in {"comtypes", "pythoncom", "win32com"}:
            raise ModuleNotFoundError("COM deshabilitado durante las pruebas automáticas", name=fullname)


_offline = OfflineCom()


def pytest_sessionstart(session):
    sys.meta_path.insert(0, _offline)


def pytest_sessionfinish(session, exitstatus):
    sys.meta_path.remove(_offline)


@pytest.fixture(autouse=True)
def temporary_workspace(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
