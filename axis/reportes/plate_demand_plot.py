"""Puntos firmados y referencias de visualización, sin dictámenes de resistencia."""

import numpy as np
from axis.presentation.pm_coordinates import plot_coordinates


def reference_kind(case):
    return case.get("display_reference", "confirmed" if "force" in case else "etabs_unmapped")


def is_envelope(case):
    raw = case.get("raw_force", case.get("force", {}))
    return str(raw.get("Step Type", raw.get("StepType", ""))).strip().lower() in ("max", "min")


def draw_demands(axis, cases, *, unmapped=False):
    stories = sorted({str(c.get("raw_force", c.get("force", {})).get("Story", "Demanda")) for c in cases})
    colors = ("#994099", "#2176ae", "#b25d21", "#376e58", "#666666")
    coordinates = []
    for index, story in enumerate(stories):
        selected = [case for case in cases if (reference_kind(case) == "etabs_unmapped") == unmapped
                    and str(case.get("raw_force", case.get("force", {})).get("Story", "Demanda")) == story]
        if not selected:
            continue
        forces = [case.get("display_force", case.get("force", case.get("raw_force"))) for case in selected]
        values = np.array([[force[key] for key in ("P", "M2", "M3")] for force in forces], dtype=float)
        displayed = plot_coordinates(values)
        axis.scatter(*displayed.T, color=colors[index % len(colors)], marker="o",
                     s=28, depthshade=False, label=f"{story} ({len(values)})")
        coordinates.extend(values)
    if coordinates:
        axis.legend(loc="upper left", fontsize=7)
    return np.asarray(coordinates).reshape(-1, 3)


def demand_caption(cases):
    if not cases:
        return "Sin demandas guardadas para esta sección."
    envelopes = sum(is_envelope(case) for case in cases)
    text = f"{len(cases)} demandas ETABS; {envelopes} Max/Min (no simultáneos)."
    if any(reference_kind(case) == "provisional" for case in cases):
        text += " Referencia provisional: giro/desplazamientos declarados; ejes/origen SIN CONFIRMAR."
    if any(reference_kind(case) == "etabs_unmapped" for case in cases):
        text += " Demandas sin correspondencia: panel independiente en ejes ETABS."
    placements = {case.get("axes", {}).get("placement_rotation_deg", 0) for case in cases} - {0}
    if placements:
        degrees = ", ".join(f"{angle:g}°" for angle in sorted(placements))
        text += f" Colocación de geometría respecto a SD: {degrees}; esfuerzos en la referencia del pier."
    if any(case.get("state") == "SIN VERIFICAR" for case in cases):
        text += " Hay controles SIN VERIFICAR."
    return text
