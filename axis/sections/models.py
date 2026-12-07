"""Contratos geométricos de sección: cm, kgf/cm²; x=local 2, y=local 3."""

from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Bar:
    x: float
    y: float
    diameter: float
    tag: str = ""
    role: str = "longitudinal"

    @property
    def area(self):
        return math.pi * self.diameter**2 / 4


@dataclass(frozen=True)
class Section:
    name: str
    regions: tuple  # (outer ring, holes), all coordinates in cm
    bars: tuple[Bar, ...]
    fc: float
    fy: float
    es: float = 2000000.0

    def __post_init__(self):
        if not self.name or not self.regions or not self.bars:
            raise ValueError("La sección requiere nombre, concreto y barras discretas.")
        if not all(math.isfinite(v) and v > 0 for v in (self.fc, self.fy, self.es)):
            raise ValueError("Los materiales deben ser positivos y finitos.")
        if self.fc * 0.0980665 < 17 or self.fy / self.es >= 0.003:
            raise ValueError("El motor E.060 requiere f'c >=17 MPa y fy/Es <0.003.")
        for bar in self.bars:
            if not all(math.isfinite(v) for v in (bar.x, bar.y, bar.diameter)) or bar.diameter <= 0:
                raise ValueError("Barra con posición o diámetro inválidos.")


def beta1(fc):
    """E.060 10.2.7.3, interpolación 28 a 56 MPa, entrada en kgf/cm²."""
    return min(0.85, max(0.65, 0.85 - 0.20 * (fc * 0.0980665 - 28) / 28))


def reduction(compression, balanced, fc, area):
    """E.060 9.3.2.2: resuelve la interpolación implícita en phi*Pn, no ACI por epsilon_t."""
    if compression <= 0:
        return 0.90
    limit = min(0.1 * fc * area, 0.70 * max(0.0, balanced))
    return max(0.70, 0.90 / (1 + 0.20 * compression / limit)) if limit > 0 else 0.70
