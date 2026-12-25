"""Visualización PMM separada de la comprobación numérica."""

from __future__ import annotations
from axis.cli.pm_common import List, _MPLCURSORS_AVAILABLE, mplcursors
from axis.cli.pm_render import _tooltip_esfuerzo
from axis.cli.pm_tooltip_state import _attach_esc_dismiss_tooltips, _cursor_sobre_punto, _quitar_seleccion_mplcursors


def _attach_hover_mplcursors(capas: List[tuple], state: dict) -> list:
    """Tooltips con mplcursors (fiable en 3D). Retorna lista de cursores."""
    if not _MPLCURSORS_AVAILABLE:
        return []
    cursors: list = []
    for artist, rows in capas:
        if artist is None or not rows:
            continue
        labels = [_tooltip_esfuerzo(r) for r in rows]
        cursor = mplcursors.cursor(artist, hover=True)
        cursors.append(cursor)

        @cursor.connect("add")
        def _on_add(sel, labels=labels, cursor=cursor):
            if state.get("suppressed"):
                _quitar_seleccion_mplcursors(cursor, sel)
                return
            i = sel.index
            if i is not None and 0 <= i < len(labels):
                sel.annotation.set_text(labels[i])
            bbox = sel.annotation.get_bbox_patch()
            if bbox is not None:
                bbox.set(facecolor="wheat", edgecolor="gray", alpha=0.95)
            sel.annotation.set_fontsize(9)

    return cursors


def _attach_hover_tooltips_fallback(
    fig,
    ax,
    capas: List[tuple],
    state: dict,
) -> None:
    """
    Fallback sin mplcursors: picker + etiqueta junto al cursor (píxeles de figura).
    """
    annot = fig.annotate(
        "",
        xy=(0, 0),
        xycoords="figure pixels",
        xytext=(14, 14),
        textcoords="offset pixels",
        bbox=dict(boxstyle="round,pad=0.45", fc="wheat", ec="gray", alpha=0.95),
        fontsize=9,
        visible=False,
        zorder=200,
    )
    state["fallback_annot"] = annot

    def on_motion(event):
        if event.x is None or event.y is None:
            return
        if state.get("suppressed"):
            if not _cursor_sobre_punto(capas, event):
                state["suppressed"] = False
            if annot.get_visible():
                annot.set_visible(False)
                fig.canvas.draw_idle()
            return
        encontrado = False
        for artist, rows in capas:
            if artist is None or not rows:
                continue
            try:
                cont, ind = artist.contains(event)
            except Exception:
                cont, ind = False, None
            if not cont or ind is None or len(ind.get("ind", [])) == 0:
                continue
            idx = int(ind["ind"][0])
            if idx < 0 or idx >= len(rows):
                continue
            annot.xy = (event.x, event.y)
            annot.set_text(_tooltip_esfuerzo(rows[idx]))
            annot.set_visible(True)
            encontrado = True
            break
        if not encontrado and annot.get_visible():
            annot.set_visible(False)
        fig.canvas.draw_idle()

    fig.canvas.mpl_connect("motion_notify_event", on_motion)


def _attach_hover_tooltips(
    fig,
    ax,
    capas: List[tuple],
) -> None:
    """Tooltips al pasar el mouse; ESC oculta hasta salir de los puntos."""
    state: dict = {"suppressed": False, "fallback_annot": None}
    cursors = _attach_hover_mplcursors(capas, state)
    if not cursors:
        _attach_hover_tooltips_fallback(fig, ax, capas, state)
    _attach_esc_dismiss_tooltips(fig, capas, cursors, state)
