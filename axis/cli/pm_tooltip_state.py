"""Visualización PMM separada de la comprobación numérica."""

from __future__ import annotations
from axis.cli.pm_common import List


def _cursor_sobre_punto(capas: List[tuple], event) -> bool:
    """True si el mouse está sobre algún punto de esfuerzo."""
    if event.x is None or event.y is None:
        return False
    for artist, rows in capas:
        if artist is None or not rows:
            continue
        try:
            cont, ind = artist.contains(event)
            if cont and ind is not None and len(ind.get("ind", [])) > 0:
                return True
        except Exception:
            pass
    return False


def _quitar_seleccion_mplcursors(cursor, sel) -> None:
    """Quita una selección con la API oficial (no tocar annotation.remove)."""
    try:
        cursor.remove_selection(sel)
    except (ValueError, KeyError, RuntimeError):
        pass


def _limpiar_selecciones_mplcursors(cursors: list) -> None:
    """Vacía selecciones sin usar la propiedad .selections (evita RuntimeError)."""
    for cur in cursors:
        for sel in list(getattr(cur, "_selections", ())):
            _quitar_seleccion_mplcursors(cur, sel)


def _es_tecla_escape(event) -> bool:
    k = (getattr(event, "key", None) or "").lower()
    return k in ("escape", "esc")


def _activar_supresion_tooltips(fig, cursors: list, state: dict) -> None:
    """Oculta todos los tooltips y bloquea hover hasta salir de los puntos."""
    state["suppressed"] = True
    _limpiar_selecciones_mplcursors(cursors)
    for cur in cursors:
        cur.enabled = False
    ann = state.get("fallback_annot")
    if ann is not None:
        ann.set_visible(False)
    fig.canvas.draw_idle()


def _attach_esc_dismiss_tooltips(
    fig,
    capas: List[tuple],
    cursors: list,
    state: dict,
) -> None:
    """ESC: oculta datos; se reactiva al alejar el mouse de todos los puntos."""

    def on_key(event):
        if not _es_tecla_escape(event):
            return
        _activar_supresion_tooltips(fig, cursors, state)

    def on_motion_mientras_suprimido(event):
        if not state.get("suppressed"):
            return
        for cur in cursors:
            cur.enabled = False
        ann = state.get("fallback_annot")
        if ann is not None:
            ann.set_visible(False)
        if not _cursor_sobre_punto(capas, event):
            state["suppressed"] = False
            for cur in cursors:
                cur.enabled = True
            fig.canvas.draw_idle()

    fig.canvas.mpl_connect("key_press_event", on_key)
    fig.canvas.mpl_connect("motion_notify_event", on_motion_mientras_suprimido)

    # TkAgg (Windows): ESC aunque el foco no esté en el canvas de matplotlib
    try:
        win = fig.canvas.manager.window
        win.bind("<Escape>", lambda _e: _activar_supresion_tooltips(fig, cursors, state))
    except Exception:
        pass
