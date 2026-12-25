"""Caras y cortes con N=-P_ETABS; momentos y datos originales conservados."""

import math
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from mpl_toolkits.mplot3d.art3d import Path3DCollection
from axis.reportes.plate_surface_plot import draw_surfaces, surface_mesh


def example():
    points = []
    for degree in (0, 90, 180, 270):
        for axial, radius in ((-50, 10), (0, 30), (20, 0)):
            angle = math.radians(degree)
            points.append(dict(p=axial, m2=radius * math.sin(angle), m3=radius * math.cos(angle), angle=degree))
    return points


def test_mesh_has_a_nonzero_area_axial_closure():
    triangles = surface_mesh(example())
    cap = triangles[np.all(np.isclose(triangles[:, :, 0], -50), axis=1)]
    assert len(cap) >= 4
    assert np.any(np.linalg.norm(np.cross(cap[:, 1] - cap[:, 0], cap[:, 2] - cap[:, 0]), axis=1) > 1)
    assert triangles[:, :, 0].min() == -50


def test_renderer_draws_surface_faces_and_both_principal_cuts(tmp_path, monkeypatch):
    captured = []
    original = plt.close

    def capture(figure):
        if hasattr(figure, "axes"):
            captured.append(figure)
        original(figure)

    monkeypatch.setattr(plt, "close", capture)
    metadata = {kind: {"converged": True} for kind in ("nominal", "ultimate")}
    path, principal = draw_surfaces("test", dict(nominal=example(), ultimate=example(), surface_accuracy=metadata), [], tmp_path, 1)
    assert path.is_file() and principal.is_file()
    surfaces = [ax for fig in captured for ax in fig.axes if hasattr(ax, "get_zlim")]
    assert len(surfaces) == 2
    for axis in surfaces:
        assert any(isinstance(artist, Poly3DCollection) and artist.get_paths() for artist in axis.collections)
        assert axis.get_zlim()[0] < axis.get_zlim()[1]
        assert axis.get_zlim()[0] < -20 and axis.get_zlim()[1] > 50
        assert "compresión +" in axis.get_zlabel()
    cuts = [ax for fig in captured for ax in fig.axes if not hasattr(ax, "get_zlim")]
    assert [axis.get_xlabel() for axis in cuts] == ["M2 [tf m]", "M3 [tf m]"]


def capture_render(monkeypatch, tmp_path, cases):
    captured = []
    close = plt.close

    def collect(fig):
        if hasattr(fig, "axes"):
            captured.append(fig)
        close(fig)

    monkeypatch.setattr(plt, "close", collect)
    draw_surfaces("S1", dict(nominal=example(), ultimate=example()), cases, tmp_path, 1)
    return captured


def test_pending_and_max_min_points_are_visible_signed_and_not_clipped(tmp_path, monkeypatch):
    raw = dict(P=-10, M2=-8, M3=95, Story="Story1", Pier="MEX-1", **{"Step Type": "Max"})
    cases = [
        dict(raw_force=raw, display_force=raw, display_reference="provisional", state="SIN VERIFICAR"),
        dict(
            raw_force={**raw, "P": 5, "M3": -70, "Step Type": ""},
            display_force={**raw, "P": 5, "M3": -70},
            display_reference="provisional",
            state="SIN VERIFICAR",
        ),
    ]
    figures = capture_render(monkeypatch, tmp_path, cases)
    axes = [a for fig in figures for a in fig.axes if hasattr(a, "get_zlim")]
    for axis in axes:
        points = [artist for artist in axis.collections if isinstance(artist, Path3DCollection)]
        values = np.concatenate([np.column_stack(artist._offsets3d) for artist in points])
        assert sorted(values[:, 0]) == [-70, 95]
        assert sorted(values[:, 2]) == [-5, 10]
        assert axis.get_xlim()[0] < -70 < 95 < axis.get_xlim()[1]
    labels = " ".join(text.get_text() for fig in figures for text in fig.texts)
    labels = " ".join(labels.split())
    assert "SIN CONFIRMAR" in labels and "1 Max/Min" in labels and "MEX-1" in labels
    assert raw["P"] == -10 and cases[1]["display_force"]["P"] == 5


def test_unmapped_etabs_points_use_a_separate_reference_panel(tmp_path, monkeypatch):
    force = dict(P=-10, M2=-8, M3=95)
    figures = capture_render(monkeypatch, tmp_path, [dict(raw_force=force, display_force=force, display_reference="etabs_unmapped")])
    axes = [a for fig in figures for a in fig.axes if hasattr(a, "get_zlim")]
    assert len(axes) == 3
    assert all(not any(isinstance(a, Path3DCollection) for a in axis.collections) for axis in axes[:2])
    points = [a for a in axes[2].collections if isinstance(a, Path3DCollection)]
    assert np.column_stack(points[0]._offsets3d).tolist() == [[95, -8, 10]]
    assert force["P"] == -10
    assert "ETABS" in axes[2].get_xlabel()


def test_report_points_are_native_design_rows_without_reference_top_or_generated_subcombinations(tmp_path, monkeypatch):
    bottom = dict(P=-10, M2=-8, M3=15, Story="Story1", Location="Bottom", **{"Step Type": "Max"})
    top = dict(bottom, M3=95, Location="Top")
    derived = dict(bottom, P=-30, M2=100, M3=-200)
    cases = [dict(raw_force=bottom, display_force=bottom, display_reference="confirmed", state="CUMPLE",
                  design_cases=[dict(force=derived)]),
             dict(raw_force=top, display_force=top, display_reference="confirmed", reference_only=True, state="REFERENCIA")]
    figures = capture_render(monkeypatch, tmp_path, cases)
    axes = [a for fig in figures for a in fig.axes if hasattr(a, "get_zlim")]
    for axis in axes:
        points = [artist for artist in axis.collections if isinstance(artist, Path3DCollection)]
        assert len(points) == 1
        assert np.column_stack(points[0]._offsets3d).tolist() == [[15, -8, 10]]
        assert axis.get_legend_handles_labels()[1] == ["Story1 (1)"]
    assert not any("subcomb" in text.get_text() for fig in figures for text in fig.texts)
    assert bottom["P"] == -10 and derived["P"] == -30
