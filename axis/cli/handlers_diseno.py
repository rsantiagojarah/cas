"""Compatibilidad pública del módulo handlers_diseno; implementaciones por responsabilidad."""

from axis.cli.diseno_common import (
    FLUJO_CORTANTE_LOSA,
    FLUJO_CORTANTE_VIGA,
    FLUJO_FLEXION_LOSA,
    FLUJO_FLEXION_VIGA,
    _nombres_momentos_estructurados,
)
from axis.cli.diseno_flexion import handle_flexion_losa, handle_flexion_viga, handle_results_flexion
from axis.cli.diseno_inertia import handle_inercia_fisurada
from axis.cli.diseno_losa_input import handle_losa_cortante, handle_losa_define, handle_losa_delete, handle_losa_list, handle_losa_momento
from axis.cli.diseno_shear import handle_cortante_calc, handle_cortante_losa, handle_cortante_viga, handle_results_cortante
from axis.cli.diseno_shear_display import _format_cortante_calc_pasos, _tn
from axis.cli.diseno_viga_input import handle_viga_define, handle_viga_delete, handle_viga_list
from axis.cli.diseno_viga_moments import _es_entero_positivo, _filas_momentos_orden_flexion, handle_viga_momento
from axis.cli.diseno_viga_shear import _filas_cortante_orden_flexion, handle_viga_cortante
