"""Composición del monolito: registra contratos, nunca ejecuta cálculos al arrancar."""

from axis.core.loading import LazyCallable
from axis.core.registry import declare_operation
from axis.features.catalog import discover_features


def bind(feature, target, features):
    by_name = {item.name: item for item in features}
    required, pending = set(), list(feature.requires)
    while pending:
        name = pending.pop()
        if name in required:
            continue
        required.add(name)
        if name in by_name:
            pending.extend(by_name[name].requires)
    return LazyCallable(feature.name, target, feature.essential, sorted(required), sorted(required - by_name.keys()))


def install_operations():
    features, _ = discover_features()
    for feature in features:
        for operation in feature.operations:
            declare_operation(operation.scope, operation.name, bind(feature, operation.target, features))


def build_commands():
    features, _ = discover_features()
    handlers = {}
    for feature in features:
        for command in feature.commands:
            if command.key in handlers:
                raise ValueError(f"Comando duplicado: {command.key}")
            handlers[command.key] = bind(feature, command.target, features)
    return handlers
