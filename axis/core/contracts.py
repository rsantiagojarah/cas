"""Contratos pequeños de extensión; no importan implementaciones ni adaptadores."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Protocol, Sequence


class Operation(Protocol):
    def __call__(self, data: dict) -> dict: ...


class Command(Protocol):
    def __call__(self, arguments: list[str]) -> str: ...


@dataclass(frozen=True)
class CommandSpec:
    key: str | tuple[str, ...]
    target: str


@dataclass(frozen=True)
class OperationSpec:
    scope: str
    name: str
    target: str


@dataclass(frozen=True)
class FeatureSpec:
    name: str
    commands: tuple[CommandSpec, ...] = ()
    operations: tuple[OperationSpec, ...] = ()
    essential: bool = False
    requires: tuple[str, ...] = ()


@dataclass(frozen=True)
class WallSources:
    """Exportaciones tabulares originales; la coordinación no necesita conocer COM."""

    project: Callable[[], Path]
    forces: Callable[[str], tuple[Sequence[Mapping[str, object]], str]]
    stories: Callable[[], tuple[Mapping[str, float], Mapping[str, float]]]
    contacts: Callable[[str, list[str]], Mapping[int, tuple[float, float]]]
    reset: Callable[[], None]
