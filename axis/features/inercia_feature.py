"""Descriptor ligero: inercia."""

from axis.core.contracts import CommandSpec, FeatureSpec, OperationSpec

FEATURE = FeatureSpec(
    name="inercia",
    essential=False,
    commands=(
        CommandSpec(("inercia", "fisurada"), "axis.cli.diseno_inertia:handle_inercia_fisurada"),
        CommandSpec(("inercia", "define"), "axis.cli.inercia_input:handle_ie_define"),
        CommandSpec(("inercia", "list"), "axis.cli.inercia_input:handle_ie_list"),
        CommandSpec(("inercia", "delete"), "axis.cli.inercia_input:handle_ie_delete"),
        CommandSpec(("inercia", "seccion"), "axis.cli.inercia_input:handle_ie_seccion"),
        CommandSpec(("inercia", "calcular"), "axis.cli.inercia_calculation:handle_ie_calcular"),
        CommandSpec("lambda", "axis.cli.inercia_long_term:handle_ie_lambda"),
    ),
    operations=(OperationSpec("inercia", "fisurada", "axis.operations.inercia_fisurada:inercia_fisurada"),),
)
