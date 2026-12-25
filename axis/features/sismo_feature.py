"""Descriptor ligero: sismo."""

from axis.core.contracts import CommandSpec, FeatureSpec, OperationSpec

FEATURE = FeatureSpec(
    name="sismo",
    essential=False,
    commands=(CommandSpec("sismo", "axis.cli.sismo_handlers:handle_sismo"),),
    operations=(),
)
