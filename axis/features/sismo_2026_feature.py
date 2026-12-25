"""Descriptor ligero: sismo_2026."""

from axis.core.contracts import CommandSpec, FeatureSpec, OperationSpec

FEATURE = FeatureSpec(
    name="sismo_2026",
    essential=False,
    commands=(CommandSpec(("sismo", "2026"), "axis.cli.sismo_handlers_2026:handle_sismo_2026"),),
    operations=(),
)
