"""Fachada compatible de visualización 3D de interacción."""

from axis.cli.pm_render import (
    _split_esfuerzos_p,
    _mu_equiv,
    _tooltip_esfuerzo,
    _scatter_esfuerzos,
    _dibujar_superficie_pm,
    _ajustar_ejes,
)
from axis.cli.pm_tooltip_state import (
    _cursor_sobre_punto,
    _quitar_seleccion_mplcursors,
    _limpiar_selecciones_mplcursors,
    _es_tecla_escape,
    _activar_supresion_tooltips,
    _attach_esc_dismiss_tooltips,
)
from axis.cli.pm_hover import _attach_hover_mplcursors, _attach_hover_tooltips_fallback, _attach_hover_tooltips
from axis.cli.pm_views import _dibujar_esfuerzos_con_hover, plot_superficie_interaccion, save_superficie_interaccion
