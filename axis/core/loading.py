"""Carga diferida de un punto de entrada; fallos de negocio conservan su identidad."""

from __future__ import annotations

import importlib
import os
from axis.core.exceptions import FeatureUnavailable


def disabled_features():
    return frozenset(part.strip().lower() for part in os.environ.get("CAS_DISABLED_FEATURES", "").split(",") if part.strip())


class LazyCallable:
    def __init__(self, feature, target, essential=False, requires=(), missing=()):
        module, separator, attribute = target.partition(":")
        if not separator or not module.startswith("axis.") or not attribute.isidentifier():
            raise ValueError(f"Punto de entrada inválido: {target}")
        self.feature = feature
        self.target = target
        self.module = module
        self.attribute = attribute
        self.essential = essential
        self.requires = tuple(requires)
        self.missing = tuple(missing)

    def resolve(self):
        disabled = disabled_features()
        if self.missing:
            raise FeatureUnavailable(f"Función '{self.feature}': faltan dependencias {self.missing}.")
        if (not self.essential and self.feature in disabled) or disabled.intersection(self.requires):
            raise FeatureUnavailable(f"Función '{self.feature}' deshabilitada; revise CAS_DISABLED_FEATURES.")
        try:
            module = importlib.import_module(self.module)
        except Exception as exc:
            raise FeatureUnavailable(f"No se pudo cargar '{self.feature}' ({self.module}): {exc}") from exc
        try:
            function = getattr(module, self.attribute)
        except AttributeError as exc:
            raise FeatureUnavailable(f"Falta el punto de entrada {self.target}.") from exc
        if not callable(function):
            raise FeatureUnavailable(f"El punto de entrada no es invocable: {self.target}")
        return function

    def __call__(self, *args, **kwargs):
        function = self.resolve()
        # Solo la carga se envuelve; un error del cálculo no se convierte en ausencia del módulo.
        return function(*args, **kwargs)
