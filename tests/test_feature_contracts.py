"""Contratos de registro y conservación de los comandos públicos de CAS."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from axis.bootstrap import bind, build_commands
from axis.core.contracts import CommandSpec, FeatureSpec
from axis.core.exceptions import DuplicateOperationError, FeatureUnavailable, InvalidInput
from axis.core.loading import LazyCallable
from axis.core.registry import REGISTRY, declare_operation, register
from axis.engine.engine import run
from axis.features.catalog import discover_features


def test_original_commands_and_all_entry_points_remain_available():
    baseline = json.loads((Path(__file__).parent / "fixtures/cli_commands.json").read_text(encoding="utf-8"))
    original = {tuple(key) if isinstance(key, list) else key for key in baseline}
    handlers = build_commands()
    added = {"modules", "muros", "placas", ("columna", "ejes"), ("columna", "iniciar"),
             ("columna", "editar"), ("columna", "superficies"), ("columna", "cortante")}
    assert set(handlers) == original | added
    features, problems = discover_features()
    assert not problems
    for handler in handlers.values():
        assert callable(handler.resolve()), handler.target
    for feature in features:
        for operation in feature.operations:
            assert callable(REGISTRY[operation.scope, operation.name].resolve())


def test_register_preserves_the_lazy_gate_after_import(monkeypatch):
    # Use a real entry point so the decorator and the catalog describe the same callable.
    from axis.operations.placeholder import test_operation as operation

    key = ("contract", "same_target")
    gate = LazyCallable("optional", "axis.operations.placeholder:test_operation")
    monkeypatch.setitem(REGISTRY, key, gate)
    assert register(*key)(operation) is operation
    assert REGISTRY[key] is gate
    monkeypatch.setenv("CAS_DISABLED_FEATURES", "optional")
    with pytest.raises(FeatureUnavailable):
        run(*key, {})


def test_duplicate_operations_and_commands_are_rejected(monkeypatch):
    key = ("contract", "duplicate")
    monkeypatch.setitem(REGISTRY, key, lambda data: data)
    with pytest.raises(DuplicateOperationError):
        register(*key)(lambda data: {})
    with pytest.raises(DuplicateOperationError):
        declare_operation(*key, lambda data: {})
    feature = FeatureSpec("duplicate", commands=(CommandSpec("same", "axis.cli.handlers:handle_info"),) * 2)
    monkeypatch.setattr("axis.bootstrap.discover_features", lambda: ((feature,), ()))
    with pytest.raises(ValueError, match="Comando duplicado"):
        build_commands()


def test_business_errors_are_not_relabelled_as_loading_errors(monkeypatch):
    def calculation(data):
        raise InvalidInput("Falta geometría")

    monkeypatch.setattr("axis.core.loading.importlib.import_module", lambda name: SimpleNamespace(calculate=calculation))
    with pytest.raises(InvalidInput, match="Falta geometría") as failure:
        LazyCallable("contract", "axis.fake:calculate")({})
    assert not isinstance(failure.value, FeatureUnavailable)


def test_import_failure_reports_the_feature_and_preserves_its_cause(monkeypatch):
    def broken_import(name):
        raise RuntimeError("Dependencia incompatible")

    monkeypatch.setattr("axis.core.loading.importlib.import_module", broken_import)
    with pytest.raises(FeatureUnavailable, match="optional") as failure:
        LazyCallable("optional", "axis.fake:calculate")({})
    assert isinstance(failure.value.__cause__, RuntimeError)


def test_transitive_dependencies_can_be_disabled_or_removed(monkeypatch):
    first = FeatureSpec("first", requires=("second",))
    second = FeatureSpec("second", requires=("third",))
    third = FeatureSpec("third")
    bound = bind(first, "axis.operations.placeholder:test_operation", (first, second, third))
    monkeypatch.setenv("CAS_DISABLED_FEATURES", "third")
    with pytest.raises(FeatureUnavailable, match="deshabilitada"):
        bound({})
    monkeypatch.delenv("CAS_DISABLED_FEATURES")
    with pytest.raises(FeatureUnavailable, match="faltan dependencias"):
        bind(first, "axis.operations.placeholder:test_operation", (first, second))({})


def test_essential_commands_ignore_their_own_disable_switch(monkeypatch):
    monkeypatch.setenv("CAS_DISABLED_FEATURES", "project")
    assert "Funciones de CAS" in build_commands()["modules"]([])
