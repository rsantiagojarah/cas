"""Compatibilidad pública del módulo irregularidades_verificacion; implementaciones por responsabilidad."""

from axis.sismico.irregular_discontinuity import (
    verificar_discontinuidad_extrema,
    verificar_discontinuidad_extrema_todos,
    verificar_discontinuidad_por_desalineamiento,
    verificar_discontinuidad_por_longitud_desplazamiento,
    verificar_discontinuidad_sistemas,
    verificar_discontinuidad_sistemas_todos,
    verificar_discontinuidad_unificado,
    verificar_discontinuidad_unificado_desalineamiento,
)
from axis.sismico.irregular_mass import (
    verificar_geometrica_vertical,
    verificar_geometrica_vertical_todos,
    verificar_masa,
    verificar_masa_todos,
)
from axis.sismico.irregular_plan import (
    verificar_diafragma,
    verificar_diafragma_todos,
    verificar_esquinas_entrantes,
    verificar_esquinas_entrantes_todos,
    verificar_sistemas_no_paralelos,
    verificar_sistemas_no_paralelos_todos,
)
from axis.sismico.irregular_rigidity import (
    verificar_extrema_rigidez,
    verificar_extrema_rigidez_todos,
    verificar_piso_blando,
    verificar_piso_blando_todos,
    verificar_rigidez_unificado,
)
from axis.sismico.irregular_strength import (
    verificar_extrema_resistencia,
    verificar_extrema_resistencia_todos,
    verificar_piso_debil,
    verificar_piso_debil_todos,
    verificar_resistencia_unificado,
)
from axis.sismico.irregular_torsion import calcular_relativos_desde_absolutos, verificar_torsional, verificar_torsional_todos
