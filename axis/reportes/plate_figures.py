"""Figuras desde resultados persistidos; no consulta modelos ni recalcula capacidades."""

import math
import numpy as np


def figures(data, output):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    paths = {}
    for index, (name, section) in enumerate(data.get("sections", {}).items(), 1):
        if "error" in section:
            continue
        cases = [case for wall in data["walls"] for story in wall["stories"] if story["section"] == name for case in story.get("cases", [])]
        definition = section["definition"]
        fig, ax = plt.subplots(figsize=(7, 2.6))
        for outer, holes in definition["regions"]:
            for ring in (outer, *holes):
                ring = np.array([*ring, ring[0]])
                ax.plot(ring[:, 0], ring[:, 1], color="black", linewidth=1)
        for bar in definition["bars"]:
            ax.add_patch(plt.Circle((bar["x"], bar["y"]), bar["diameter"] / 2, color="#145da0"))
        candidates = [case for case in cases if case.get("c_nominal", {}).get("c_cm") is not None]
        if candidates:
            governing = max(candidates, key=lambda case: case.get("radial_ratio") or 0)
            neutral = governing["c_nominal"]
            angle = math.radians(neutral["normal_angle_deg"])
            normal = np.array([math.cos(angle), math.sin(angle)])
            all_points = np.array([p for outer, _ in definition["regions"] for p in outer])
            center = all_points.mean(axis=0)
            # CAD import centers the concrete centroid; use its persisted value for the plane.
            origin = np.asarray(section.get("properties", {}).get("centroid_cm", [0, 0]))
            level = ((all_points - origin) @ normal).max() - neutral["c_cm"]
            point = origin + normal * level
            tangent = np.array([-normal[1], normal[0]]) * np.linalg.norm(np.ptp(all_points, axis=0)) * 0.8
            line = np.array([point - tangent, point + tangent])
            ax.plot(line[:, 0], line[:, 1], "r--", label=f"c nominal={neutral['c_cm']:.2f} cm")
            ax.legend(fontsize=8)
        ax.set(aspect="equal", xlabel="local 2 [cm]", ylabel="local 3 [cm]", title=f"{name}: geometría y barras importadas")
        bounds = np.array([p for outer, _ in definition["regions"] for p in outer])
        lower, upper = bounds.min(axis=0), bounds.max(axis=0)
        margin = np.maximum(upper - lower, 5) * 0.15
        ax.set_xlim(lower[0] - margin[0], upper[0] + margin[0])
        ax.set_ylim(lower[1] - margin[1], upper[1] + margin[1])
        ax.margins(0.15)
        fig.tight_layout()
        geometry_path = output / f"section_{index}_geometry.png"
        fig.savefig(geometry_path, dpi=160, bbox_inches="tight",pad_inches=0.1)
        plt.close(fig)
        fig = plt.figure(figsize=(8, 4.3))
        for subplot, kind in enumerate(("nominal", "ultimate"), 1):
            ax = fig.add_subplot(1, 2, subplot, projection="3d")
            curves = {}
            for point in section[kind]:
                curves.setdefault(point["angle"], []).append(point)
            for curve in curves.values():
                ax.plot([p["m3"] for p in curve], [p["m2"] for p in curve], [p["p"] for p in curve], color="#24678b", alpha=0.55, lw=0.6)
            if cases:
                forces = [c["force"] for c in cases]
                ax.scatter([f["M3"] for f in forces], [f["M2"] for f in forces], [f["P"] for f in forces], c="#c23b22", s=12)
            ax.set(xlabel="M3 [tf m]", ylabel="M2 [tf m]", zlabel="P [tf]", title="Nominal" if kind == "nominal" else "Diseño (phi)")
            ax.tick_params(labelsize=8)
        fig.suptitle(f"{name}: interacción y demandas firmadas")
        fig.tight_layout()
        diagram_path = output / f"section_{index}_interaction.png"
        fig.savefig(diagram_path, dpi=160, bbox_inches="tight",pad_inches=0.15)
        plt.close(fig)
        paths[name] = (geometry_path, diagram_path)
    return paths
