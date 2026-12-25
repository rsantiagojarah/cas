"""Dependencias de visualización; importar no crea ventanas."""

from __future__ import annotations
import math

from typing import List, Optional, Tuple

try:
    import numpy as np
    import matplotlib
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d import proj3d
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    _PLOT_AVAILABLE = True
except ImportError:
    _PLOT_AVAILABLE = False

from axis.cli.pm_plotter_utils import filter_points

P_RANGO = Tuple[float, float]

try:
    import mplcursors

    _MPLCURSORS_AVAILABLE = True
except ImportError:
    mplcursors = None
    _MPLCURSORS_AVAILABLE = False
