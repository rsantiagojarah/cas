"""Sistema de registro dinámico de operaciones."""

from __future__ import annotations

from typing import Callable
from axis.core.loading import LazyCallable
from axis.core.exceptions import DuplicateOperationError

REGISTRY: dict[tuple[str, str], Callable] = {}


def register(scope: str, operation: str) -> Callable:
    """Decora una función para registrarla en el REGISTRY."""

    def decorator(func: Callable) -> Callable:
        key = (scope, operation)
        existing = REGISTRY.get(key)
        target = f"{func.__module__}:{func.__name__}"
        if isinstance(existing, LazyCallable) and existing.target == target:
            return func
        if existing is not None and existing is not func:
            raise DuplicateOperationError(f"Operación duplicada: {scope}/{operation}")
        REGISTRY[key] = func
        return func

    return decorator


def declare_operation(scope, name, implementation):
    key = (scope, name)
    if key in REGISTRY:
        raise DuplicateOperationError(f"Operación duplicada en catálogo: {scope}/{name}")
    REGISTRY[key] = implementation
