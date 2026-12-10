"""Refinamiento angular y axial con control a posteriori y límites de trabajo explícitos."""

import math
import numpy as np
from axis.interaction import InteractionSurface
from axis.sections.sampling import SurfaceSampler
from axis.sections.interpolation_error import probe_grid


def refine_surface(engine, angles=24, stations=31, ultimate=False, tolerance=0.01, max_angles=192, max_stations=201, max_refinements=12):
    if type(angles) is not int or type(stations) is not int or not 12 <= angles <= 360 or not 15 <= stations <= 401:
        raise ValueError("Use 12..360 ángulos y 15..401 estaciones iniciales.")
    if not math.isfinite(tolerance) or not 0 < tolerance <= 0.05:
        raise ValueError("surface_tolerance debe ser mayor que cero y no superar 0.05.")
    if any(type(v) is not int for v in (max_angles, max_stations, max_refinements)):
        raise ValueError("Los límites de refinamiento deben ser enteros.")
    if max_angles < angles or max_stations < stations or not 0 <= max_refinements <= 12:
        raise ValueError("Límites de refinamiento menores que la malla inicial o fuera de rango.")
    sampler = SurfaceSampler(engine, ultimate)
    angular = list(np.linspace(0, 2 * math.pi, angles, endpoint=False))
    axial = sorted(set([*np.linspace(*sampler.bounds, stations), 0.0]))
    if len(axial) > max_stations:
        raise ValueError("El límite axial no permite incluir la estación P=0 de la malla inicial.")
    reason = "Límite de iteraciones alcanzado."
    history = []
    for iteration in range(max_refinements + 1):
        points, vectors = sampler.grid(angular, axial)
        error, bad_angles, bad_axials = probe_grid(sampler, angular, axial, vectors, tolerance)
        reported_error = float(error) if math.isfinite(error) else None
        history.append({"angles": len(angular), "stations": len(axial), "estimated_relative_error": reported_error})
        if not bad_angles and not bad_axials:
            reason = "Tolerancia alcanzada en sondas angulares, axiales y centros de facetas."
            break
        if iteration == max_refinements:
            break
        if len(angular) + len(bad_angles) > max_angles or len(axial) + len(bad_axials) > max_stations:
            reason = "Límite de ángulos o estaciones alcanzado antes de la tolerancia."
            break
        new_angles = [(angular[i] + (angular[i + 1] if i + 1 < len(angular) else angular[0] + 2 * math.pi)) / 2 for i in bad_angles]
        new_axial = [(axial[i] + axial[i + 1]) / 2 for i in bad_axials]
        angular = sorted([*angular, *new_angles])
        axial = sorted([*axial, *new_axial])
    InteractionSurface(points)
    return {
        "points": points,
        "convergence": {
            "converged": not bad_angles and not bad_axials,
            "tolerance": tolerance,
            "estimated_relative_error": reported_error,
            "angles": len(angular),
            "stations": len(axial),
            "evaluated_states": len(sampler.cache),
            "history": history,
            "reason": reason,
            "method": "sondas independientes a mitad de intervalos y facetas; estimación numérica a posteriori",
        },
    }
