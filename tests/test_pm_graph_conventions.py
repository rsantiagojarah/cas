"""Los gráficos muestran compresión positiva, con igual transformación de superficies y demandas."""
from copy import deepcopy
from pathlib import Path
import numpy as np
import pytest
from matplotlib.figure import Figure
from axis.presentation.pm_coordinates import plot_coordinates, axial_range_caption
from axis.cli import pm_render
from axis.cli.pm_views import save_superficie_interaccion
from axis.interaction_mesh import build_mesh


def points():
    return [dict(angle=a, p=p, m2=m2*f, m3=m3*f)
            for a, m2, m3 in ((0, 0, 10), (90, 2, 0), (180, 0, -3), (270, -4, 0))
            for p, f in ((-100, 0), (0, 1), (30, 0))]


def test_graph_coordinates_preserve_moments_and_never_modify_raw_forces():
    raw = np.array([[-100, 1, 2], [30, -3, -4]])
    original = raw.copy()
    assert plot_coordinates(raw) == pytest.approx(np.array([[2, 1, 100], [-4, -3, -30]]))
    assert np.array_equal(raw, original)
    assert axial_range_caption(-100, 30) == "N=[-30.0,100.0] tf"


def test_surface_vertices_use_the_same_positive_compression_as_demands(monkeypatch):
    raw = points()
    original = deepcopy(raw)
    captured = {}

    class Collection:
        def __init__(self, vertices, **kwargs):
            captured["vertices"] = vertices.copy()

        def set_array(self, values):
            captured["colors"] = values.copy()

        def set_cmap(self, name):
            pass

    class Axis:
        def add_collection3d(self, artist):
            pass

    monkeypatch.setattr(pm_render, "Poly3DCollection", Collection)
    _, _, p = pm_render._dibujar_superficie_pm(Axis(), raw)
    _, mesh, _ = build_mesh(raw)
    assert captured["vertices"] == pytest.approx(plot_coordinates(mesh))
    assert captured["colors"] == pytest.approx(-mesh[:, :, 0].mean(axis=1))
    assert list(p) == [row["p"] for row in original]
    assert raw == original


def test_column_scatter_limits_and_tooltips_have_unambiguous_signs():
    axis = Figure().add_subplot(111, projection="3d")
    rows = [dict(P=-150, M2=1, M3=2), dict(P=60, M2=-3, M3=-4)]
    original = deepcopy(rows)
    artist, sources = pm_render._scatter_esfuerzos(axis, rows, color="red", label="Demanda")
    assert np.asarray(artist._offsets3d) == pytest.approx(np.array([[2, -4], [1, -3], [150, -60]]))
    pm_render._ajustar_ejes(axis, np.array([-10, 10]), np.array([-4, 4]), np.array([-100, 30]), rows)
    assert axis.get_zlim() == pytest.approx((-60, 150))
    assert not axis.zaxis_inverted()
    assert "compresión +" in axis.get_zlabel()
    assert "N = 150.0000" in pm_render._tooltip_esfuerzo(rows[0])
    assert "P_ETABS = -150.0000" in pm_render._tooltip_esfuerzo(rows[0])
    assert rows == original and sources == original
    inside, outside = pm_render._split_esfuerzos_p(rows, (-100, 30))
    assert inside == [] and outside == rows


def test_saved_column_figure_wraps_full_subtitle_and_declares_conversion(tmp_path, monkeypatch):
    captured = {}
    def save(figure, path, **kwargs):
        captured["title"] = figure.axes[0].get_title()
        captured["note"] = " ".join(text.get_text() for text in figure.texts)
        captured["zlabel"] = figure.axes[0].get_zlabel()
    monkeypatch.setattr(Figure, "savefig", save)
    subtitle = "Columnas: " + ", ".join(str(n) for n in range(1, 55))
    save_superficie_interaccion(points(), str(tmp_path / "graph.png"), subtitulo=subtitle)
    assert all(len(line) <= 96 for line in captured["title"].splitlines())
    assert " ".join(captured["title"].splitlines()[1:]) == subtitle
    assert "−P_ETABS" in captured["note"] and "compresión +" in captured["zlabel"]


def test_wall_surfaces_and_principal_diagrams_use_same_convention(tmp_path, monkeypatch):
    from axis.reportes.plate_surface_plot import draw_surfaces

    captured = {}
    def save(figure, path, **kwargs):
        captured[Path(path).name] = dict(labels=[ax.get_ylabel() for ax in figure.axes],
                                       zlabels=[ax.get_zlabel() for ax in figure.axes if hasattr(ax, "get_zlabel")],
                                       inverted=[ax.yaxis_inverted() for ax in figure.axes],
                                       zinverted=[ax.zaxis_inverted() for ax in figure.axes if hasattr(ax, "zaxis_inverted")])
    monkeypatch.setattr(Figure, "savefig", save)
    section = dict(nominal=points(), ultimate=points())
    cases = [dict(force=dict(P=-10, M2=1, M3=2, Story="S1"))]
    original = deepcopy((section, cases))
    draw_surfaces("R", section, cases, tmp_path, 1)
    assert all("compresión +" in label for label in captured["section_1_interaction.png"]["zlabels"])
    assert not any(captured["section_1_interaction.png"]["zinverted"])
    assert all("compresión +" in label for label in captured["section_1_principal.png"]["labels"])
    assert not any(captured["section_1_principal.png"]["inverted"])
    assert (section, cases) == original
