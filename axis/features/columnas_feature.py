"""Descriptor ligero: columnas."""

from axis.core.contracts import CommandSpec, FeatureSpec, OperationSpec

FEATURE = FeatureSpec(
    name="columnas",
    essential=False,
    commands=(
        CommandSpec(("columna", "props"), "axis.cli.columnas_properties:handle_columna_props"),
        CommandSpec(("columna", "props-list"), "axis.cli.columnas_properties:handle_columna_props_list"),
        CommandSpec(("columna", "props-bulk"), "axis.cli.columnas_properties_bulk:handle_columna_props_bulk"),
        CommandSpec(("columna", "props-remove"), "axis.cli.columnas_properties:handle_columna_props_remove"),
        CommandSpec(("columna", "esfuerzos"), "axis.cli.columnas_input:handle_columna_esfuerzos"),
        CommandSpec(("columna", "esfuerzos-list"), "axis.cli.columnas_input:handle_columna_esfuerzos_list"),
        CommandSpec(("columna", "story-forces"), "axis.cli.columnas_input:handle_columna_story_forces"),
        CommandSpec(("columna", "drifts"), "axis.cli.columnas_input:handle_columna_drifts"),
        CommandSpec(("columna", "alturas"), "axis.cli.columnas_input:handle_columna_alturas"),
        CommandSpec(("columna", "factor-r"), "axis.cli.columnas_input:handle_columna_factor_r"),
        CommandSpec(("columna", "asignar"), "axis.cli.columnas_assignment:handle_columna_asignar"),
        CommandSpec(("columna", "asignar-bulk"), "axis.cli.columnas_assignment:handle_columna_asignar_bulk"),
        CommandSpec(("columna", "diagrama"), "axis.cli.columnas_diagram:handle_columna_diagrama"),
        CommandSpec(("columna", "q"), "axis.cli.columnas_stability:handle_columna_q"),
        CommandSpec(("columna", "esbeltez"), "axis.cli.columnas_stability:handle_columna_esbeltez"),
        CommandSpec(("columna", "segundo-orden"), "axis.cli.columnas_stability:handle_columna_segundo_orden"),
        CommandSpec(("columna", "cm"), "axis.cli.columnas_magnification:handle_columna_cm"),
        CommandSpec(("columna", "delta"), "axis.cli.columnas_magnification:handle_columna_delta"),
        CommandSpec(("columna", "esfuerzos-fin"), "axis.cli.columnas_magnification:handle_columna_esfuerzos_finales"),
        CommandSpec(("columna", "mn"), "axis.cli.columnas_verification:handle_columna_mn"),
        CommandSpec(("columna", "estados"), "axis.cli.columnas_verification:handle_columna_estados"),
        CommandSpec(("columna", "verificacion"), "axis.cli.columnas_verification:handle_columna_verificacion"),
        CommandSpec(("columna", "resumen"), "axis.cli.columnas_summary:handle_columna_resumen"),
        CommandSpec(("columna", "etabs-import"), "axis.cli.columnas_etabs_import:handle_columna_etabs_import"),
        CommandSpec(("columna", "diseno"), "axis.cli.columnas_workflow:handle_columna_diseno"),
        CommandSpec(("columna", "etabs-diseno"), "axis.cli.columnas_workflow:handle_columna_etabs_diseno"),
        CommandSpec(("columna", "report"), "axis.cli.columnas_report:handle_columna_report"),
    ),
    operations=(),
)
