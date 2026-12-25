"""Las reglas rechazan dependencias inversas, ciclos y excepciones sin fundamento."""

import json
from pathlib import Path

import pytest
from scripts.architecture import check


@pytest.fixture
def architecture(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "axis/core").mkdir(parents=True)
    (tmp_path / "axis/cli").mkdir(parents=True)
    exceptions = {"line_limits": {}, "dependency_exceptions": [], "cycle_exceptions": []}
    (tmp_path / "docs/architecture-exceptions.json").write_text(json.dumps(exceptions), encoding="utf-8")
    return tmp_path


def test_repository_obeys_the_architecture():
    assert check(Path(__file__).resolve().parents[1]) == []


def test_guard_rejects_outward_core_dependencies_and_import_cycles(architecture):
    (architecture / "axis/core/first.py").write_text("import axis.cli.second\n", encoding="utf-8")
    (architecture / "axis/cli/second.py").write_text("import axis.core.first\n", encoding="utf-8")
    errors = check(architecture)
    assert any("Dependencia prohibida" in error for error in errors)
    assert any("Ciclo:" in error for error in errors)


def test_guard_keeps_calculations_free_of_adapters_and_file_io(architecture):
    (architecture / "axis/muros").mkdir()
    (architecture / "axis/data").mkdir()
    (architecture / "axis/data/source.py").write_text("", encoding="utf-8")
    (architecture / "axis/muros/design.py").write_text(
        'import axis.data.source\nimport comtypes.client\nopen("model.edb")\n',
        encoding="utf-8",
    )
    errors = check(architecture)
    assert any("axis.data.source" in error for error in errors)
    assert any("comtypes.client" in error for error in errors)
    assert any("open" in error for error in errors)


def test_guard_rejects_size_growth_and_unused_exceptions(architecture):
    (architecture / "axis/core/large.py").write_text("# línea\n" * 251, encoding="utf-8")
    errors = check(architecture)
    assert any("251 líneas" in error for error in errors)
    exceptions = {
        "line_limits": {"axis/core/large.py": {"max_lines": 260}},
        "dependency_exceptions": [],
        "cycle_exceptions": [],
    }
    (architecture / "docs/architecture-exceptions.json").write_text(json.dumps(exceptions), encoding="utf-8")
    assert any("incompleta" in error for error in check(architecture))
