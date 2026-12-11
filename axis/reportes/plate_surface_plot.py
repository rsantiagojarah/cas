"""Malla cerrada y cortes principales desde puntos persistidos, sin recalcular resistencias."""

import numpy as np
from axis.interaction_mesh import build_mesh, slice_segments
from axis.reportes.plate_demand_plot import draw_demands, demand_caption, reference_kind
from axis.presentation.pm_coordinates import AXIAL_LABEL, AXIAL_NOTE, compression_positive, plot_coordinates


def surface_mesh(points):
    _, triangles, scales = build_mesh(points)
    normalized = triangles / scales
    area = np.linalg.norm(np.cross(normalized[:, 1] - normalized[:, 0], normalized[:, 2] - normalized[:, 0]), axis=1)
    return triangles[area > 1e-13]


def draw_surfaces(name, section, cases, output, index):
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    cases = [case for case in cases if not case.get("reference_only")]
    unmapped = any(reference_kind(case) == "etabs_unmapped" for case in cases)
    columns = 3 if unmapped else 2
    fig = plt.figure(figsize=(4.6 * columns, 6.1))
    meshes = {}
    colors = {"nominal": "#3b82a0", "ultimate": "#d28a35"}
    for subplot, kind in enumerate(("nominal", "ultimate"), 1):
        mesh = surface_mesh(section[kind])
        meshes[kind] = mesh
        ax = fig.add_subplot(1, columns, subplot, projection="3d")
        collection = Poly3DCollection(plot_coordinates(mesh), facecolors=colors[kind], edgecolors="none", alpha=0.24)
        ax.add_collection3d(collection)
        curves = {}
        for point in section[kind]:
            curves.setdefault(point["angle"], []).append(point)
        curves = [curves[angle] for angle in sorted(curves)]
        array = plot_coordinates([[[p["p"], p["m2"], p["m3"]] for p in curve] for curve in curves])
        for station in np.unique(np.linspace(0, array.shape[1] - 1, 7, dtype=int)):
            ring = np.vstack((array[:, station], array[0, station]))
            ax.plot(*ring.T, color=colors[kind], alpha=0.85, lw=0.65)
        for curve in array[:: max(1, len(array) // 12)]:
            ax.plot(*curve.T, color=colors[kind], alpha=0.6, lw=0.5)
        coordinates = mesh.reshape(-1, 3)
        forces = draw_demands(ax, cases)
        if len(forces):
            coordinates = np.vstack((coordinates, forces))
        ax.auto_scale_xyz(*plot_coordinates(coordinates).T)
        ax.set(xlabel="M3 [tf m]", ylabel="M2 [tf m]", zlabel=AXIAL_LABEL,
               title="Nominal" if kind == "nominal" else "Diseño (phi)")
        ax.set_box_aspect((1, 1, 1.2))
        ax.view_init(elev=20, azim=-50)
        ax.tick_params(labelsize=8)
    if unmapped:
        axis = fig.add_subplot(1, columns, 3, projection="3d")
        forces = draw_demands(axis, cases, unmapped=True)
        axis.auto_scale_xyz(*plot_coordinates(forces).T)
        axis.set(xlabel="M3 ETABS [tf m]", ylabel="M2 ETABS [tf m]", zlabel=AXIAL_LABEL,
                 title="ETABS: referencia independiente")
        axis.set_box_aspect((1, 1, 1.2))
        axis.view_init(elev=20, azim=-50)
    piers = sorted({str(case.get("raw_force", case.get("force", {})).get("Pier", "")) for case in cases} - {""})
    title = " / ".join([*piers, name])
    fig.suptitle(f"{title}: superficies PMM y demandas ETABS", fontsize=13)
    accuracy = section.get("surface_accuracy", {})
    passed = all(accuracy.get(kind, {}).get("converged", False) for kind in ("nominal", "ultimate"))
    label = "Malla refinada" if passed else "Sin convergencia documentada: no usar para aprobar"
    import textwrap

    footer = f"{label}. {AXIAL_NOTE}\n" + textwrap.fill(demand_caption(cases), width=120)
    fig.text(0.5, 0.025, footer, ha="center", fontsize=9)
    fig.subplots_adjust(left=0.01, right=0.94, bottom=0.17, top=0.88, wspace=0.06)
    path = output / f"section_{index}_interaction.png"
    fig.savefig(path, dpi=180, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)
    return path, draw_principal(name, meshes, output, index)


def draw_principal(name, meshes, output, index):
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    from matplotlib.lines import Line2D

    fig, axes = plt.subplots(1, 2, figsize=(8.8, 4.2))
    colors = {"nominal": "#286d8c", "ultimate": "#b96f22"}
    for axis, moment, other in zip(axes, (1, 2), (2, 1)):
        for kind, mesh in meshes.items():
            segments = slice_segments(mesh[:, :, [other, 0, moment]], 0)
            if not segments:
                continue
            values = np.array(segments)[:, :, [1, 0]]
            values[:, :, 1] = compression_positive(values[:, :, 1])
            axis.add_collection(
                LineCollection(values, colors=colors[kind], linewidths=1.2, linestyles="solid" if kind == "nominal" else "dashed")
            )
        axis.autoscale_view()
        axis.axvline(0, color="#aaaaaa", lw=0.6)
        axis.axhline(0, color="#aaaaaa", lw=0.6)
        axis.grid(alpha=0.25)
        axis.set(xlabel=f"M{moment+1} [tf m]", ylabel=AXIAL_LABEL, title=f"Corte M{other+1} = 0")
        axis.legend(
            handles=[
                Line2D([0], [0], color=colors["nominal"], label="Nominal"),
                Line2D([0], [0], color=colors["ultimate"], ls="--", label="Diseño"),
            ],
            fontsize=9,
        )
    fig.suptitle(f"{name}: diagramas N–M2 y N–M3 (N = −P_ETABS)", fontsize=13)
    fig.tight_layout()
    path = output / f"section_{index}_principal.png"
    fig.savefig(path, dpi=180, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)
    return path
