"""Descriptor ligero: espectro_2026."""

from axis.core.contracts import CommandSpec, FeatureSpec, OperationSpec

FEATURE = FeatureSpec(
    name="espectro_2026",
    essential=False,
    commands=(CommandSpec("espectro", "axis.cli.handlers_espectro:handle_espectro"),),
    operations=(),
)
