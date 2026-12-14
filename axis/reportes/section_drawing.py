"""Dibujo de contornos y barras persistidos, compartido por las memorias estructurales."""
import numpy as np
from pathlib import Path


def draw_section(ax, definition, *, dimensions=False):
    from matplotlib.patches import Circle

    for outer, holes in definition["regions"]:
        for ring in (outer, *holes):
            coordinates = np.asarray([*ring, ring[0]])
            ax.plot(coordinates[:, 0], coordinates[:, 1], color="black", linewidth=1)
    for i, bar in enumerate(definition["bars"], 1):
        ax.add_patch(Circle((bar["x"], bar["y"]), bar["diameter"] / 2, color="#145da0"))
        if dimensions:
            ax.annotate(f"B{i}", (bar["x"], bar["y"]), xytext=(4, 4), textcoords="offset points", fontsize=9)
    bounds = np.asarray([p for outer, _ in definition["regions"] for p in outer])
    lower, upper = bounds.min(axis=0), bounds.max(axis=0)
    size = upper - lower
    span = np.maximum(size, 5)
    margin = max(span) * .24
    if dimensions:
        y = lower[1] - margin * .55
        x = upper[0] + margin * .55
        ax.annotate("", (lower[0], y), (upper[0], y), arrowprops=dict(arrowstyle="<->", color="black"))
        ax.text((lower[0] + upper[0]) / 2, y - margin * .12, f"{size[0]:.2f} cm", ha="center", va="top", fontsize=8)
        ax.annotate("", (x, lower[1]), (x, upper[1]), arrowprops=dict(arrowstyle="<->", color="black"))
        ax.text(x + margin * .1, (lower[1] + upper[1]) / 2, f"{size[1]:.2f} cm", rotation=90, va="center", fontsize=8)
    ax.set(aspect="equal", xlabel="x = +2 CAD [cm]", ylabel="y = +3 CAD [cm]")
    ax.set_xlim(lower[0] - margin, upper[0] + margin)
    ax.set_ylim(lower[1] - margin, upper[1] + margin)


def save_section_drawing(item, path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(3.2, 3.4))
    draw_section(ax, item["definition"], dimensions=True)
    fig.tight_layout()
    fig.savefig(path, dpi=170, bbox_inches="tight")
    plt.close(fig)
    return str(path)


def write_catalog_images(report, output, base):
    for index, item in enumerate(report["autonomous"]["catalog"], 1):
        if item["definition"]:
            path = Path(output) / f"{base}_seccion_{index}.png"
            item["image"] = save_section_drawing(item, path)
