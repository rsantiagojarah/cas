"""Descubre descriptores locales sin importar sus implementaciones."""

from __future__ import annotations

from functools import lru_cache
import importlib
import pkgutil
from axis.core.contracts import FeatureSpec


@lru_cache(maxsize=1)
def discover_features():
    import axis.features as package

    features, problems = [], []
    for info in sorted(pkgutil.iter_modules(package.__path__), key=lambda item: item.name):
        if not info.name.endswith("_feature"):
            continue
        try:
            descriptor = importlib.import_module(f"{package.__name__}.{info.name}").FEATURE
            if not isinstance(descriptor, FeatureSpec):
                raise ValueError("FEATURE debe implementar FeatureSpec")
            features.append(descriptor)
        except Exception as exc:
            problems.append((info.name, str(exc)))
    names = [feature.name for feature in features]
    if len(set(names)) != len(names):
        raise ValueError("Nombres duplicados de funcionalidades.")
    for feature in features:
        missing = set(feature.requires) - set(names)
        if missing:
            problems.append((feature.name, f"Dependencias ausentes: {sorted(missing)}"))
    by_name = {feature.name: feature for feature in features}

    def visit(name, path):
        if name in path:
            raise ValueError(f"Ciclo de funcionalidades: {' -> '.join((*path, name))}")
        if name in by_name:
            for dependency in by_name[name].requires:
                visit(dependency, (*path, name))

    for name in names:
        visit(name, ())
    return tuple(features), tuple(problems)
