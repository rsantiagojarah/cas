"""API compatible de comandos/cálculos; implementación separada por responsabilidad."""

from __future__ import annotations
from axis.cli.muros_common import _DEF_FIELDS, _MUROS_FIELDS, _PISOS_FIELDS, _muros_results_dir, _project, _sanitize, _strip_ansi, _to_f, pd
from axis.core.database import ELEMENT_FIELDNAMES
from axis.core.exceptions import InvalidInput
from axis.core.exceptions import NoActiveProject
from pathlib import Path
from axis.muros.constants import RNE as _RNE_MUROS_CONST
from axis.data.etabs_table_reader import clear_table_cache
from axis.core.database import ensure_data_csv_exists
from axis.cli.tables import format_table
from axis.core.project import get_active_project_path
from axis.cli.handlers import get_base_path
from axis.data.etabs_table_reader import get_table
import re
from axis.core.database import read_csv
from axis.core.database import read_json
from axis.core.database import read_results_csv
from axis.engine.engine import run
from axis.core.database import write_csv
from axis.core.database import write_json
from axis.core.database import write_results_csv
from axis.cli.muros_predimension import handle_muro_nucleo, handle_muro_list, handle_muro_delete
from axis.cli.muros_predimension_etabs import handle_muro_etabs
from axis.cli.muros_crud import handle_muro_add, handle_muro_list_data, handle_muro_delete_data
from axis.cli.muros_single import handle_muro_diseno
from axis.cli.muros_single_report import _format_design_output, _format_boundary_detail
from axis.cli.muros_results import (
    handle_muro_results,
    handle_muro_results_delete,
    handle_muro_multi_results,
    handle_muro_multi_delete,
)
from axis.cli.muros_docx import _generar_docx_muros
from axis.cli.muros_definitions import handle_muro_def, handle_muro_piso, handle_muro_pisos, handle_muro_del_piso
from axis.cli.muros_assignment import handle_muro_asignar
from axis.cli.muros_demands import _nu_junta_desde_dead_cm, _leer_story_definitions, _envolvente_por_piso
from axis.cli.muros_capacity import _filtrar_pier_forces, _max_vu_cap_por_piso_desde_combinaciones_sx
from axis.cli.muros_import_command import handle_muro_etabs_import


def _format_multi_output(r, pisos_raw, wall_def=None, df_etabs=None, pier_f=None, pp=None, sismo_dir="SX", n_sotanos=None):
    from axis.cli.muros_verification import evaluate_from_project
    from axis.cli.muros_report import render_multi

    if df_etabs is not None and "pm_resultados" not in r:
        r = evaluate_from_project(r, pisos_raw, wall_def, pp, df_etabs)
    return render_multi(r, pisos_raw, wall_def)


from axis.cli.muros_commands import handle_muro_etabs_diseno, handle_muro_multi, handle_muro_multi_report, handle_muro_report
