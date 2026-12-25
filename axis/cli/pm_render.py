"""Visualización PMM separada de la comprobación numérica."""

from __future__ import annotations
from axis.cli.pm_common import List, Optional, P_RANGO, Poly3DCollection, math, np
from axis.presentation.pm_coordinates import AXIAL_LABEL, compression_positive, plot_coordinates


def _split_esfuerzos_p(
    puntos_esfuerzo: List[dict],
    p_rango: Optional[P_RANGO],
) -> tuple[List[dict], List[dict]]:
    if not p_rango:
        return list(puntos_esfuerzo), []
    p_min, p_max = p_rango
    dentro: List[dict] = []
    fuera: List[dict] = []
    for row in puntos_esfuerzo:
        p = float(row.get("P", row.get("p", 0)))
        if (p_min - 1e-4) <= p <= (p_max + 1e-4):
            dentro.append(row)
        else:
            fuera.append(row)
    return dentro, fuera


def _mu_equiv(row: dict) -> float:
    m2 = float(row.get("M2", row.get("m2", 0)))
    m3 = float(row.get("M3", row.get("m3", 0)))
    return math.sqrt(m2**2 + m3**2)


def _tooltip_esfuerzo(row: dict) -> str:
    """Texto del tooltip: columna, caso, Pu, Mu, M2, M3 (y Ratio si viene en row)."""
    p = float(row.get("P", row.get("p", 0)))
    m2 = float(row.get("M2", row.get("m2", 0)))
    m3 = float(row.get("M3", row.get("m3", 0)))
    mu = _mu_equiv(row)
    lineas: List[str] = []
    un = str(row.get("Unique_Name", "")).strip()
    caso = str(row.get("Load_Case", "")).strip()
    story = str(row.get("Story", "")).strip()
    if story or un or caso:
        pref = " | ".join(x for x in (story, f"Col {un}" if un else "", caso) if x)
        lineas.append(pref)
    lineas.append(f"N = {compression_positive(p):.4f} tf (compresión +)")
    lineas.append(f"P_ETABS = {p:.4f} tf")
    lineas.append(f"Mu = {mu:.4f} Tn·m")
    lineas.append(f"M2 = {m2:.4f} Tn·m  |  M3 = {m3:.4f} Tn·m")
    ratio = row.get("Ratio")
    if ratio is not None and str(ratio).strip() not in ("", "None"):
        lineas.append(f"Ratio = {ratio}")
    return "\n".join(lineas)


def _scatter_esfuerzos(
    ax,
    rows: List[dict],
    *,
    color: str,
    label: str,
    size: int = 100,
):
    """Dibuja esfuerzos; retorna (artist, rows) para tooltips."""
    if not rows:
        return None, []
    p_esf = [float(r.get("P", r.get("p", 0))) for r in rows]
    m2_esf = [float(r.get("M2", r.get("m2", 0))) for r in rows]
    m3_esf = [float(r.get("M3", r.get("m3", 0))) for r in rows]
    artist = ax.scatter(
        m3_esf,
        m2_esf,
        compression_positive(np.asarray(p_esf)),
        color=color,
        marker="o",
        s=size,
        zorder=10,
        alpha=0.9,
        label=label,
        picker=True,
        pickradius=12,
        edgecolors="black" if color == "darkorange" else "darkred",
        linewidths=1.5,
    )
    return artist, rows


def _dibujar_superficie_pm(
    ax,
    puntos_clean: List[dict],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    m3_all = np.array([float(p["m3"]) for p in puntos_clean])
    m2_all = np.array([float(p["m2"]) for p in puntos_clean])
    pu_all = np.array([float(p["p"]) for p in puntos_clean])

    from axis.interaction_mesh import build_mesh

    _, mesh, _ = build_mesh(puntos_clean)
    triangles = plot_coordinates(mesh)
    collection = Poly3DCollection(triangles, alpha=0.22, edgecolor="navy", linewidths=0.25)
    collection.set_array(triangles[:, :, 2].mean(axis=1))
    collection.set_cmap("viridis_r")
    ax.add_collection3d(collection)

    return m3_all, m2_all, pu_all


def _ajustar_ejes(
    ax,
    m3_all: np.ndarray,
    m2_all: np.ndarray,
    pu_all: np.ndarray,
    puntos_esfuerzo: Optional[List[dict]],
) -> None:
    ax.set_xlabel("M3 [tf m] (eje local 3)", fontsize=12, fontweight="bold")
    ax.set_ylabel("M2 [tf m] (eje local 2)", fontsize=12, fontweight="bold")
    ax.set_zlabel(AXIAL_LABEL, fontsize=12, fontweight="bold")
    ax.grid(True, alpha=0.3)
    all_m3 = list(m3_all) + [float(r.get("M3", r.get("m3", 0))) for r in puntos_esfuerzo or []]
    all_m2 = list(m2_all) + [float(r.get("M2", r.get("m2", 0))) for r in puntos_esfuerzo or []]
    ax.set_xlim([min(all_m3), max(all_m3)])
    ax.set_ylim([min(all_m2), max(all_m2)])
    z_min, z_max = float(compression_positive(pu_all.max())), float(compression_positive(pu_all.min()))
    if puntos_esfuerzo:
        p_esf = [compression_positive(float(r.get("P", r.get("p", 0)))) for r in puntos_esfuerzo]
        if p_esf:
            z_min = min(z_min, min(p_esf))
            z_max = max(z_max, max(p_esf))
    ax.set_zlim([z_min, z_max])
