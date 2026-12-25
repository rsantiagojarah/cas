"""Visualización PMM separada de la comprobación numérica."""

from __future__ import annotations
from axis.cli.pm_common import List, Optional, P_RANGO, _PLOT_AVAILABLE, filter_points, plt
from axis.cli.pm_hover import _attach_hover_tooltips
from axis.cli.pm_render import _ajustar_ejes, _dibujar_superficie_pm, _scatter_esfuerzos, _split_esfuerzos_p
from axis.presentation.pm_coordinates import AXIAL_NOTE, wrapped_title


def _set_title(fig, ax, title, subtitle):
    ax.set_title(wrapped_title(title, subtitle), fontsize=13, fontweight="bold", pad=20)
    fig.text(0.5, 0.015, AXIAL_NOTE, ha="center", fontsize=9)


def _dibujar_esfuerzos_con_hover(
    fig,
    ax,
    puntos_esfuerzo: List[dict],
    p_rango: Optional[P_RANGO],
) -> None:
    dentro, fuera = _split_esfuerzos_p(puntos_esfuerzo, p_rango)
    capas: List[tuple] = []
    art_d, rows_d = _scatter_esfuerzos(
        ax,
        dentro,
        color="red",
        label="Esfuerzos dentro del rango axial del diagrama",
    )
    if art_d is not None:
        capas.append((art_d, rows_d))
    art_f, rows_f = _scatter_esfuerzos(
        ax,
        fuera,
        color="darkorange",
        size=140,
        label="Esfuerzos FUERA del rango axial del diagrama",
    )
    if art_f is not None:
        capas.append((art_f, rows_f))
    if capas:
        _attach_hover_tooltips(fig, ax, capas)


def plot_superficie_interaccion(
    puntos_diagrama: List[dict],
    titulo: str = "Superficie de Interacción",
    subtitulo: Optional[str] = None,
    puntos_esfuerzo: Optional[List[dict]] = None,
    p_rango: Optional[P_RANGO] = None,
) -> None:
    """
    Grafica la superficie de interacción 3D.

    p_rango: (P_min, P_max) del diagrama en Tn; esfuerzos fuera se marcan en naranja.
    Pase el mouse sobre un punto rojo/naranja (Pu, Mu, caso). ESC oculta el cuadro de datos.
    """
    if not _PLOT_AVAILABLE:
        raise RuntimeError("Para graficar se necesitan matplotlib y scipy. Instale: pip install matplotlib scipy") from None
    if not puntos_diagrama:
        raise ValueError("No hay puntos del diagrama para graficar.")

    puntos_clean = list(puntos_diagrama)
    if p_rango is None:
        p_rango = (min(float(p["p"]) for p in puntos_clean), max(float(p["p"]) for p in puntos_clean))
    fig = plt.figure(figsize=(12, 9))
    ax = fig.add_subplot(111, projection="3d")

    m3_all, m2_all, pu_all = _dibujar_superficie_pm(ax, puntos_clean)

    _set_title(fig, ax, titulo, subtitulo)
    _ajustar_ejes(ax, m3_all, m2_all, pu_all, puntos_esfuerzo)

    if puntos_esfuerzo:
        _dibujar_esfuerzos_con_hover(fig, ax, puntos_esfuerzo, p_rango)

    ax.view_init(elev=20, azim=45)
    if puntos_esfuerzo:
        ax.legend(loc="best", fontsize=9)
    fig.tight_layout(rect=(0, 0.04, 1, 0.98))
    try:
        fig.canvas.manager.set_window_title(str(fig.canvas.manager.get_window_title() or "Diagrama P-M") + "  |  ESC = ocultar datos")
    except Exception:
        pass
    fig.canvas.draw_idle()
    plt.show()


def save_superficie_interaccion(
    puntos_diagrama: List[dict],
    output_path: str,
    titulo: str = "Superficie de Interacción",
    subtitulo: Optional[str] = None,
    puntos_esfuerzo: Optional[List[dict]] = None,
    p_rango: Optional[P_RANGO] = None,
) -> str:
    """Igual que plot_superficie_interaccion pero guarda PNG (sin tooltips)."""
    if not _PLOT_AVAILABLE:
        raise RuntimeError("Para graficar se necesitan matplotlib y scipy. Instale: pip install matplotlib scipy") from None
    if not puntos_diagrama:
        raise ValueError("No hay puntos del diagrama para graficar.")

    puntos_clean = list(puntos_diagrama)
    if p_rango is None:
        p_rango = (min(float(p["p"]) for p in puntos_clean), max(float(p["p"]) for p in puntos_clean))
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg

    fig = Figure(figsize=(12, 9))
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111, projection="3d")

    m3_all, m2_all, pu_all = _dibujar_superficie_pm(ax, puntos_clean)

    _set_title(fig, ax, titulo, subtitulo)
    _ajustar_ejes(ax, m3_all, m2_all, pu_all, puntos_esfuerzo)

    if puntos_esfuerzo:
        dentro, fuera = _split_esfuerzos_p(puntos_esfuerzo, p_rango)
        _scatter_esfuerzos(
            ax,
            dentro,
            color="red",
            label="Esfuerzos dentro del rango axial del diagrama",
        )
        _scatter_esfuerzos(
            ax,
            fuera,
            color="darkorange",
            size=140,
            label="Esfuerzos FUERA del rango axial del diagrama",
        )

    ax.view_init(elev=20, azim=45)
    if puntos_esfuerzo:
        ax.legend(loc="best", fontsize=9)
    fig.tight_layout(rect=(0, 0.04, 1, 0.98))
    fig.savefig(output_path, dpi=200)
    fig.clear()
    return output_path
