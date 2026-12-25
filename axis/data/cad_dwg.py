"""Lectura COM de un DWG ya abierto; no abre, guarda, selecciona ni edita dibujos."""

from pathlib import Path


def read_dwg(path, layers, tolerance):
    import comtypes.client

    app = comtypes.client.GetActiveObject("AutoCAD.Application", dynamic=True)
    expected = str(Path(path).resolve()).casefold()
    matches = [doc for doc in app.Documents if str(Path(doc.FullName).resolve()).casefold() == expected]
    if len(matches) != 1:
        raise ValueError("El DWG indicado debe estar abierto en AutoCAD; alternativamente exporte DXF.")
    result = []
    selected = {layer.casefold() for layer in layers}
    for entity in matches[0].ModelSpace:
        layer, kind = str(entity.Layer), str(entity.ObjectName)
        if layer.casefold() not in selected:
            continue
        normal = tuple(entity.Normal) if hasattr(entity, "Normal") else (0, 0, 1)
        if any(abs(a - b) > 1e-9 for a, b in zip(normal, (0, 0, 1))):
            raise ValueError("DWG: use entidades XY con normal +Z o exporte DXF transformado.")
        if kind == "AcDbCircle":
            center = tuple(entity.Center)
            result.append(
                {
                    "kind": "circle",
                    "center": center[:2],
                    "z": center[2],
                    "radius": float(entity.Radius),
                    "layer": layer,
                    "handle": str(entity.Handle),
                }
            )
        elif kind == "AcDbPolyline":
            if not entity.Closed:
                raise ValueError(f"Polilínea abierta: {entity.Handle}")
            coordinates = list(entity.Coordinates)
            if any(abs(entity.GetBulge(i)) > 1e-12 for i in range(len(coordinates) // 2)):
                raise ValueError("DWG con arcos: exporte DXF para discretizar los bulges con tolerancia controlada.")
            result.append(
                {
                    "kind": "polygon",
                    "points": list(zip(coordinates[::2], coordinates[1::2])),
                    "z": float(entity.Elevation),
                    "layer": layer,
                    "handle": str(entity.Handle),
                }
            )
        else:
            raise ValueError(f"DWG: {kind} en capa estructural; explote bloques en una copia o use DXF.")
    return result
