"""Arranque en procesos nuevos y módulos físicamente ausentes en copias temporales."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import textwrap

import pytest
from axis.features.catalog import discover_features

ROOT = Path(__file__).resolve().parents[1]
OPTIONAL = tuple(feature for feature in discover_features()[0] if not feature.essential)


def fresh(code, workspace, package_root=ROOT, disabled=""):
    offline = """
import importlib.abc
import sys
class OfflineCom(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'comtypes', 'pythoncom', 'win32com'}:
            raise ModuleNotFoundError('Offline contract test', name=fullname)
sys.meta_path.insert(0, OfflineCom())
"""
    result = subprocess.run(
        [sys.executable, "-B", "-c", offline + textwrap.dedent(code)],
        cwd=workspace,
        env=dict(os.environ, PYTHONPATH=str(package_root), CAS_DISABLED_FEATURES=disabled, MPLBACKEND="Agg"),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert result.returncode == 0, result.stdout
    return result.stdout


def test_startup_and_help_do_not_load_optional_libraries(tmp_path):
    fresh(
        """
        import sys
        from axis.cli.cli import parse_and_execute
        assert 'CAS' in parse_and_execute(['cas', 'help'])
        assert 'cas muros' in parse_and_execute(['cas', 'help', 'muros'])
        assert 'cas muros' in parse_and_execute(['cas', 'muros', 'help'])
        assert 'muros' in parse_and_execute(['cas', 'modules'])
        assert not any(n.startswith(('axis.operations.', 'axis.data.', 'axis.muros.', 'axis.columnas.')) for n in sys.modules)
        assert not {'pandas', 'numpy', 'matplotlib', 'fpdf', 'docx', 'comtypes', 'pythoncom'} & sys.modules.keys()
    """,
        tmp_path,
    )


def test_calculation_and_normalization_imports_do_not_load_com_adapters(tmp_path):
    fresh(
        """
        import sys
        import axis.sismico.tables_e030_2026
        import axis.muros.single_story
        import axis.columnas.analysis
        assert not any(n.startswith('axis.data.') for n in sys.modules)
        from axis.data.wall_forces import normalize_pier_forces
        assert callable(normalize_pier_forces)
        assert 'axis.data.etabs_connection' not in sys.modules
    """,
        tmp_path,
    )


@pytest.mark.parametrize("failure", ['raise RuntimeError("Broken descriptor")', "invalid syntax ["])
def test_bad_optional_descriptor_is_reported_without_blocking_projects(failure, tmp_path):
    copied = tmp_path / "package"
    shutil.copytree(ROOT / "axis", copied / "axis", ignore=shutil.ignore_patterns("__pycache__"))
    (copied / "axis/features/broken_feature.py").write_text(failure, encoding="utf-8")
    fresh(
        """
        from axis.cli.cli import parse_and_execute
        assert 'broken_feature' in parse_and_execute(['cas', 'modules'])
        assert 'creado' in parse_and_execute(['cas', 'new', 'available'])
    """,
        tmp_path,
        package_root=copied,
    )


@pytest.mark.parametrize("feature", OPTIONAL, ids=lambda feature: feature.name)
def test_disabling_one_feature_preserves_the_workspace_and_other_operations(feature, tmp_path):
    commands = [command.key for command in feature.commands]
    operations = [(operation.scope, operation.name) for operation in feature.operations]
    fresh(
        f"""
        from axis.cli.cli import parse_and_execute, HANDLERS
        from axis.engine.engine import run
        from axis.core.exceptions import FeatureUnavailable
        for key in {commands!r}:
            try:
                HANDLERS[key]([])
            except FeatureUnavailable:
                pass
            else:
                raise AssertionError(key)
        for scope, operation in {operations!r}:
            try:
                run(scope, operation, {{}})
            except FeatureUnavailable:
                pass
            else:
                raise AssertionError((scope, operation))
        assert 'creado' in parse_and_execute(['cas', 'new', 'isolation'])
        assert 'isolation' in parse_and_execute(['cas', 'info'])
        if {feature.name!r} != 'diagnostics':
            assert run('test', 'run', {{}}) == {{'status': 'ok'}}
        if {feature.name!r} != 'vigas_losas':
            assert callable(HANDLERS[('flexion', 'losa')].resolve())
    """,
        tmp_path,
        disabled=feature.name,
    )


@pytest.mark.parametrize("feature", OPTIONAL, ids=lambda feature: feature.name)
def test_absent_implementation_and_descriptor_only_affect_their_feature(feature, tmp_path):
    # All deletions occur within pytest's temporary package copy, never the working tree.
    copied = tmp_path / "package"
    shutil.copytree(ROOT / "axis", copied / "axis", ignore=shutil.ignore_patterns("__pycache__"))
    target = feature.commands[0].target if feature.commands else feature.operations[0].target
    module, attribute = target.split(":")
    implementation = copied.joinpath(*module.split(".")).with_suffix(".py")
    assert implementation.is_relative_to(copied)
    implementation.unlink()
    fresh(
        f"""
        from axis.cli.cli import parse_and_execute
        from axis.core.loading import LazyCallable
        from axis.core.exceptions import FeatureUnavailable
        assert 'creado' in parse_and_execute(['cas', 'new', 'missing'])
        try:
            LazyCallable({feature.name!r}, {target!r})([])
        except FeatureUnavailable:
            pass
        else:
            raise AssertionError('An absent implementation must be reported')
        from axis.features.catalog import discover_features
        from axis.bootstrap import build_commands
        from axis.core.registry import REGISTRY
        handlers = build_commands()
        for other in discover_features()[0]:
            if other.name != {feature.name!r}:
                for command in other.commands:
                    assert callable(handlers[command.key].resolve()), command.target
                for operation in other.operations:
                    assert callable(REGISTRY[operation.scope, operation.name].resolve()), operation.target
    """,
        tmp_path,
        package_root=copied,
    )
    descriptor = copied / "axis/features" / f"{feature.name}_feature.py"
    descriptor.unlink()
    fresh(
        f"""
        from axis.cli.cli import parse_and_execute
        from axis.features.catalog import discover_features
        assert {feature.name!r} not in {{f.name for f in discover_features()[0]}}
        assert 'Funciones de CAS' in parse_and_execute(['cas', 'modules'])
        assert 'missing' in parse_and_execute(['cas', 'info'])
    """,
        tmp_path,
        package_root=copied,
    )
