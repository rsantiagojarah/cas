"""Descriptor ligero: muros."""

from axis.core.contracts import CommandSpec, FeatureSpec, OperationSpec

FEATURE = FeatureSpec(
    name="muros",
    essential=False,
    commands=(
        CommandSpec(("muro", "nucleo"), "axis.cli.muros_predimension:handle_muro_nucleo"),
        CommandSpec(("muro", "list"), "axis.cli.muros_predimension:handle_muro_list"),
        CommandSpec(("muro", "delete"), "axis.cli.muros_predimension:handle_muro_delete"),
        CommandSpec(("muro", "etabs"), "axis.cli.muros_predimension_etabs:handle_muro_etabs"),
        CommandSpec(("muro", "add"), "axis.cli.muros_crud:handle_muro_add"),
        CommandSpec(("muro", "data"), "axis.cli.muros_crud:handle_muro_list_data"),
        CommandSpec(("muro", "remove"), "axis.cli.muros_crud:handle_muro_delete_data"),
        CommandSpec(("muro", "diseno"), "axis.cli.muros_single:handle_muro_diseno"),
        CommandSpec(("muro", "results"), "axis.cli.muros_results:handle_muro_results"),
        CommandSpec(("muro", "report"), "axis.cli.muros_commands:handle_muro_report"),
        CommandSpec(("muro", "results-delete"), "axis.cli.muros_results:handle_muro_results_delete"),
        CommandSpec(("muro", "def"), "axis.cli.muros_definitions:handle_muro_def"),
        CommandSpec(("muro", "piso"), "axis.cli.muros_definitions:handle_muro_piso"),
        CommandSpec(("muro", "pisos"), "axis.cli.muros_definitions:handle_muro_pisos"),
        CommandSpec(("muro", "del-piso"), "axis.cli.muros_definitions:handle_muro_del_piso"),
        CommandSpec(("muro", "asignar"), "axis.cli.muros_assignment:handle_muro_asignar"),
        CommandSpec(("muro", "multi"), "axis.cli.muros_commands:handle_muro_multi"),
        CommandSpec(("muro", "multi-results"), "axis.cli.muros_results:handle_muro_multi_results"),
        CommandSpec(("muro", "multi-report"), "axis.cli.muros_commands:handle_muro_multi_report"),
        CommandSpec(("muro", "multi-delete"), "axis.cli.muros_results:handle_muro_multi_delete"),
        CommandSpec(("muro", "etabs-diseno"), "axis.cli.muros_commands:handle_muro_etabs_diseno"),
        CommandSpec(("muro", "etabs-import"), "axis.cli.muros_import_command:handle_muro_etabs_import"),
    ),
    operations=(
        OperationSpec("diseno", "muro", "axis.operations.muros_diseno:diseno_muro"),
        OperationSpec("diseno", "muro_multi", "axis.operations.muros_diseno:diseno_muro_multi"),
        OperationSpec("predimension", "muro_nucleo", "axis.operations.muros_nucleo:predimension_muro_nucleo"),
    ),
)
