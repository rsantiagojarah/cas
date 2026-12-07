"""Descriptor ligero: diagnostics."""

from axis.core.contracts import CommandSpec, FeatureSpec, OperationSpec

FEATURE = FeatureSpec(
    name="diagnostics",
    essential=False,
    commands=(),
    operations=(OperationSpec("test", "run", "axis.operations.placeholder:test_operation"),),
)
