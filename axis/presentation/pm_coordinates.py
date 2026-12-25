"""Coordenadas gráficas PMM; las demandas y capacidades guardadas conservan P de ETABS."""
import textwrap
import numpy as np

AXIAL_LABEL = "N [tf] (compresión +)"
AXIAL_NOTE = "N = −P_ETABS; compresión (+), tracción (−). M2 y M3 conservan sus signos."


def compression_positive(p):
    return -p


def plot_coordinates(values):
    """De (..., P/M2/M3) a (..., M3/M2/N), con N=-P y sin modificar el original."""
    result = np.asarray(values, dtype=float)[..., [2, 1, 0]].copy()
    result[..., 2] = compression_positive(result[..., 2])
    return result


def axial_range_caption(p_min, p_max):
    return f"N=[{compression_positive(p_max):.1f},{compression_positive(p_min):.1f}] tf"


def wrapped_title(title, subtitle=None):
    lines = [title]
    if subtitle:
        lines.extend(textwrap.wrap(subtitle, width=96, break_long_words=False, break_on_hyphens=False))
    return "\n".join(lines)
