"""Compatibilidad pública del módulo handlers_inercia; implementaciones por responsabilidad."""

from axis.cli.inercia_calculation import handle_ie_calcular
from axis.cli.inercia_common import FLUJO_IE_PROMEDIO
from axis.cli.inercia_input import _datos_ie_desde_elemento, handle_ie_define, handle_ie_delete, handle_ie_list, handle_ie_seccion
from axis.cli.inercia_long_term import FLUJO_LAMBDA, XI_TIEMPO, _parse_xi, handle_ie_lambda
