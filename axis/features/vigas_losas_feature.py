"""Descriptor ligero: vigas_losas."""

from axis.core.contracts import CommandSpec, FeatureSpec, OperationSpec

FEATURE = FeatureSpec(
    name="vigas_losas",
    essential=False,
    commands=(
        # «columna» aquí es una columna de la tabla de vigas (comando histórico).
        CommandSpec(("edit", "columna"), "axis.cli.handlers_vigas:handle_edit_columna"),
        CommandSpec(("add", "viga"), "axis.cli.handlers_vigas:handle_add_viga"),
        CommandSpec(("list", "vigas"), "axis.cli.handlers_vigas:handle_list_vigas"),
        CommandSpec(("edit", "viga"), "axis.cli.handlers_vigas:handle_edit_viga"),
        CommandSpec(("delete", "viga"), "axis.cli.handlers_vigas:handle_delete_viga"),
        CommandSpec(("flexion", "viga"), "axis.cli.diseno_flexion:handle_flexion_viga"),
        CommandSpec(("flexion", "losa"), "axis.cli.diseno_flexion:handle_flexion_losa"),
        CommandSpec(("losa", "define"), "axis.cli.diseno_losa_input:handle_losa_define"),
        CommandSpec(("losa", "list"), "axis.cli.diseno_losa_input:handle_losa_list"),
        CommandSpec(("losa", "delete"), "axis.cli.diseno_losa_input:handle_losa_delete"),
        CommandSpec(("losa", "momento"), "axis.cli.diseno_losa_input:handle_losa_momento"),
        CommandSpec(("losa", "cortante"), "axis.cli.diseno_losa_input:handle_losa_cortante"),
        CommandSpec(("cortante", "losa"), "axis.cli.diseno_shear:handle_cortante_losa"),
        CommandSpec(("viga", "define"), "axis.cli.diseno_viga_input:handle_viga_define"),
        CommandSpec(("viga", "list"), "axis.cli.diseno_viga_input:handle_viga_list"),
        CommandSpec(("viga", "delete"), "axis.cli.diseno_viga_input:handle_viga_delete"),
        CommandSpec(("viga", "momento"), "axis.cli.diseno_viga_moments:handle_viga_momento"),
        CommandSpec(("viga", "cortante"), "axis.cli.diseno_viga_shear:handle_viga_cortante"),
        CommandSpec(("results", "flexion"), "axis.cli.diseno_flexion:handle_results_flexion"),
        CommandSpec(("cortante", "viga"), "axis.cli.diseno_shear:handle_cortante_viga"),
        CommandSpec(("cortante", "calc"), "axis.cli.diseno_shear:handle_cortante_calc"),
        CommandSpec(("results", "cortante"), "axis.cli.diseno_shear:handle_results_cortante"),
    ),
    operations=(
        OperationSpec("cortante", "viga", "axis.operations.cortante:cortante_viga"),
        OperationSpec("cortante", "calc", "axis.operations.cortante:cortante_calc"),
        OperationSpec("cortante", "losa", "axis.operations.cortante:cortante_losa"),
        OperationSpec("flexion", "viga", "axis.operations.flexion:flexion_viga"),
        OperationSpec("flexion", "losa", "axis.operations.flexion:flexion_losa"),
    ),
)
