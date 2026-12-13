"""Consistencia de propiedades de esbeltez con la geometría y materiales de la sección CAD."""
import math
import numpy as np
from axis.columnas.validation import number


def check_fiber_properties(prop, assignment, bundle):
    if bundle.get("error"):
        raise ValueError(bundle["error"])
    if str(assignment.get("EjesConfirmados", "")).casefold() not in ("true", "si", "sí", "1"):
        raise ValueError("Referencia CAD-ETABS pendiente; revise ejes, origen y cambios de geometría.")
    definition, properties = bundle["definition"], bundle["properties"]
    theta = math.radians(number(assignment.get("Giro"), "Giro"))
    rotation = np.array([[math.cos(theta), -math.sin(theta)], [math.sin(theta), math.cos(theta)]])
    inertia = rotation @ np.asarray(properties["inertia_cm4"]) @ rotation.T
    expected = {"fc": definition["fc"], "fy": definition["fy"], "Ag": properties["area_cm2"],
                "Ix": float(inertia[1, 1]), "Iy": float(inertia[0, 0])}
    for name, value in expected.items():
        actual = number(prop.get(name), name, positive=True)
        if not math.isclose(actual, value, rel_tol=1e-4, abs_tol=1e-5):
            raise ValueError(f"Propiedad {name}={actual:g} distinta de CAD/fibras ({value:g}); actualice columna props.")
    if abs(inertia[0, 1]) > 1e-6 * math.sqrt(inertia[0, 0] * inertia[1, 1]):
        raise ValueError("I23 no nulo: la superficie es válida, pero el método de esbeltez requiere ejes principales.")
    points = np.asarray([point for outer, _ in definition["regions"] for point in outer], dtype=float)
    depths = np.ptp(points @ rotation.T, axis=0)
    if not np.isfinite(depths).all() or (depths <= 0).any():
        raise ValueError("Dimensiones CAD inválidas para el momento mínimo.")
    return {"h2": float(depths[0]), "h3": float(depths[1]), "Depth_Source": "contorno CAD en ejes locales ETABS"}
