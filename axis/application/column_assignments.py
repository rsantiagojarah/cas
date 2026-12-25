"""Asignaciones explícitas y referencias manuales, con validación previa a guardar."""
from axis.core.database import read_csv, read_json
from axis.data.column_project import encode_csv, encode_json, publish
from axis.columnas.axes import vertical_frame


def assign_diagrams(project, names, nominal, ultimate=None, axes=None, *, only_missing=False):
    ultimate = ultimate or nominal
    diagrams = read_json(project, "diagramas.json") or {}
    if not diagrams.get(nominal + "_nominal") or not diagrams.get(ultimate + "_ultimo"):
        raise ValueError("Falta el diagrama nominal o de diseño solicitado; no se sustituye por otro.")
    rows = read_csv(project, "col_asignaciones")
    requested = set(names)
    existing = {str(row["Unique_Name"]).upper(): row for row in rows}
    known = {str(row["Unique_Name"]).upper() for name in ("col_esfuerzos", "col_props") for row in read_csv(project, name)}
    if not requested or any(str(name).upper() not in known for name in requested):
        raise ValueError("Hay columnas sin esfuerzos ni propiedades; revise sus nombres.")
    updated = 0
    for name in sorted(requested):
        normalized = str(name).upper()
        if only_missing and normalized in existing:
            continue
        record = {"Unique_Name": name, "Diagrama_Nominal": nominal, "Diagrama_Ultimo": ultimate,
                  "EjesConfirmados": False, "Giro": "", "Origen2": "", "Origen3": ""}
        record.update(axes or {})
        existing[normalized] = record
        updated += 1
    publish(project, {"elements/col_asignaciones.csv": encode_csv(list(existing.values()))})
    return updated


def set_manual_axes(project, names, angle):
    frames = read_json(project, "col_ejes.json") or {}
    known = {str(row["Unique_Name"]) for name in ("col_esfuerzos", "col_props") for row in read_csv(project, name)}
    if not names or set(names) - known:
        raise ValueError("Columna no encontrada en los datos preparados.")
    for name in names:
        frames[name] = vertical_frame(angle)
    publish(project, {"elements/col_ejes.json": encode_json(frames)})
