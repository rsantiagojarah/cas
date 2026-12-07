"""Compatibilidad pública del módulo handlers_columnas; implementaciones por responsabilidad."""

from axis.cli.columnas_assignment import (
    _expand_un_tokens,
    _format_asignaciones_table,
    _parse_asignar_bulk_diagramas,
    _unique_names_from_esfuerzos,
    _upsert_col_asignacion,
    handle_columna_asignar,
    handle_columna_asignar_bulk,
)
from axis.cli.columnas_common import (
    PROCEDIMIENTO_COLUMNAS_E060,
    _DELTA_HEADER_MAP,
    _col_results_dir,
    _esfuerzos_station_0,
    _is_station_0,
    _project,
    _story_from_esfuerzos,
    _to_f,
)
from axis.cli.columnas_diagram import handle_columna_diagrama
from axis.cli.columnas_diagram_data import (
    _clave_ratio_verif,
    _columnas_asignadas_a_diagrama,
    _diagnostico_pm_diagrama,
    _esfuerzos_para_diagrama,
    _mapa_ratios_verificacion,
    _nombres_diagramas_disponibles,
    _puntos_superficie_diagrama,
)
from axis.cli.columnas_etabs_import import handle_columna_etabs_import
from axis.cli.columnas_etabs_source import (
    _etabs_column_forces,
    _etabs_story_definitions,
    _etabs_story_drifts,
    _etabs_story_forces,
    _find_col,
)
from axis.cli.columnas_input import (
    handle_columna_alturas,
    handle_columna_drifts,
    handle_columna_esfuerzos,
    handle_columna_esfuerzos_list,
    handle_columna_factor_r,
    handle_columna_story_forces,
)
from axis.cli.columnas_magnification import handle_columna_cm, handle_columna_delta, handle_columna_esfuerzos_finales
from axis.cli.columnas_properties import handle_columna_props, handle_columna_props_list, handle_columna_props_remove
from axis.cli.columnas_properties_bulk import handle_columna_props_bulk
from axis.cli.columnas_properties_parse import (
    _column_targets_from_esfuerzos,
    _ec_from_fc,
    _is_numeric,
    _normalize_col_props_rows,
    _parse_col_props_values,
    _upsert_col_props_row,
)
from axis.cli.columnas_report import handle_columna_report
from axis.cli.columnas_summary import handle_columna_resumen
from axis.cli.columnas_report_assets import _generar_docx_columnas, _imagenes_diagramas_columnas, _sanitize_section
from axis.cli.columnas_stability import handle_columna_esbeltez, handle_columna_q, handle_columna_segundo_orden
from axis.cli.columnas_verification import handle_columna_estados, handle_columna_mn, handle_columna_verificacion
from axis.cli.columnas_workflow import handle_columna_diseno, handle_columna_etabs_diseno
