"""Descriptor ligero: irregularidades."""

from axis.core.contracts import CommandSpec, FeatureSpec, OperationSpec

FEATURE = FeatureSpec(
    name="irregularidades",
    essential=False,
    commands=(
        CommandSpec("irregular", "axis.cli.handlers_irregular:handle_irregular"),
        CommandSpec(("irregular", "2026"), "axis.cli.handlers_irregular_2026:handle_irregular_2026"),
    ),
    operations=(),
)
