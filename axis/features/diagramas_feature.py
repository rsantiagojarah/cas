"""Descriptor ligero: diagramas."""

from axis.core.contracts import CommandSpec, FeatureSpec, OperationSpec

FEATURE = FeatureSpec(
    name="diagramas",
    essential=False,
    commands=(
        CommandSpec(("diagrama", "add"), "axis.cli.diagramas_catalog:handle_diagrama_add"),
        CommandSpec(("diagrama", "list"), "axis.cli.diagramas_catalog:handle_diagrama_list"),
        CommandSpec(("diagrama", "plot"), "axis.cli.diagramas_plot:handle_diagrama_plot"),
        CommandSpec(("diagrama", "check-pm"), "axis.cli.diagramas_check:handle_diagrama_check_pm"),
    ),
    operations=(),
)
