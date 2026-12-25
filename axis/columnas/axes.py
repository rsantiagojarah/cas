"""Relación entre estabilidad global, flexión local y referencia de la superficie PMM."""
import math
import numpy as np
from axis.columnas.validation import number
from axis.interaction import transform_demand


def global_directions(frame, local_direction):
    if not frame or frame.get("error"):
        raise ValueError((frame or {}).get("error", "Sin referencia de ejes del elemento."))
    matrix = np.asarray(frame["matrix"], float).reshape(3, 3)
    if not np.isfinite(matrix).all() or not np.allclose(matrix.T @ matrix, np.eye(3), atol=1e-7):
        raise ValueError("Matriz local/global inválida.")
    if not np.isclose(np.linalg.det(matrix), 1, atol=1e-7) or abs(matrix[2, 0]) < 1 - 1e-7:
        raise ValueError("La verificación actual requiere una columna vertical y una base derecha.")
    axis = 1 if local_direction == "X" else 2
    return [direction for index, direction in enumerate(("X", "Y")) if abs(matrix[index, axis]) > 1e-7]


def diagram_force(assignment, p, m2, m3):
    if str(assignment.get("EjesConfirmados", "")).casefold() not in {"true", "si", "sí", "1"}:
        raise ValueError("Confirme ejes/origen: columna asignar ... EJES giro d2_m d3_m.")
    values = {"rotation_deg": number(assignment.get("Giro"), "Giro"),
              "d2_m": number(assignment.get("Origen2"), "Origen2"), "d3_m": number(assignment.get("Origen3"), "Origen3")}
    return transform_demand(p, m2, m3, **values)


def vertical_frame(angle):
    theta = math.radians(number(angle, "Ángulo global del eje local 2"))
    c, s = math.cos(theta), math.sin(theta)
    return {"matrix": [0, c, -s, 0, s, c, 1, 0, 0], "source": "manual: columna vertical, ángulo global de +2"}
