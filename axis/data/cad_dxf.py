"""Lectura DXF, bloques transformados y curvas a tolerancia explícita; nunca escribe CAD."""

from pathlib import Path
import ezdxf
from ezdxf.path import make_path


def read_dxf(path, layers, tolerance):
    document = ezdxf.readfile(str(path))
    result = []
    selected = {layer.casefold() for layer in layers}

    def visit(entity, inherited=None, prefix=""):
        layer = entity.dxf.layer
        layer = inherited if layer == "0" and inherited else layer
        kind = entity.dxftype()
        handle = prefix + str(entity.dxf.get("handle", "virtual"))
        if kind == "INSERT":
            for i, virtual in enumerate(entity.virtual_entities()):
                visit(virtual, layer, handle + f"/{i}/")
            return
        if layer.casefold() not in selected:
            return
        if kind == "CIRCLE":
            center = tuple(entity.dxf.center)
            if abs(entity.dxf.extrusion.z - 1) > 1e-9:
                raise ValueError("Los círculos deben estar en el plano XY, normal +Z.")
            result.append(
                {
                    "kind": "circle",
                    "center": center[:2],
                    "z": center[2],
                    "radius": float(entity.dxf.radius),
                    "layer": layer,
                    "handle": handle,
                }
            )
        elif kind in ("LWPOLYLINE", "POLYLINE"):
            closed = entity.closed if kind == "LWPOLYLINE" else entity.is_closed
            if not closed:
                raise ValueError(f"Polilínea abierta en {layer}, handle {handle}.")
            points = [tuple(v) for v in make_path(entity).flattening(tolerance)]
            if max(p[2] for p in points) - min(p[2] for p in points) > tolerance:
                raise ValueError("El contorno CAD no es plano XY.")
            result.append({"kind": "polygon", "points": [p[:2] for p in points], "z": points[0][2], "layer": layer, "handle": handle})
        else:
            raise ValueError(f"Entidad {kind} no admitida en capa estructural {layer}; use polilínea cerrada o círculo.")

    for entity in document.modelspace():
        visit(entity)
    if not result:
        raise ValueError(f"Sin entidades estructurales en {Path(path).name}; revise capas y ModelSpace.")
    return result
