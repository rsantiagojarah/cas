"""Activación y actualización de entradas transversales, sin cálculos en los adaptadores."""
import json
from pathlib import Path
from axis.columnas.shear_config import validate_shear_config
from axis.data.column_project import encode_csv, encode_json, publish, read_inputs


def activate_shear(project, path):
    path = Path(path).resolve()
    config = validate_shear_config(json.loads(path.read_text(encoding="utf-8-sig")))
    model = read_inputs(project).get("import", {}).get("model")
    config["model"] = model
    publish(project, {"elements/col_cortante.json": encode_json(config)})
    return config


def import_shear(project, *, capture=None):
    inputs = read_inputs(project)
    metadata = inputs.get("import", {})
    combinations = metadata.get("combinations")
    if not metadata.get("model") or not combinations:
        raise ValueError("Importe primero el modelo con columna etabs-import.")
    if capture is None:
        from axis.data.column_capture import capture_columns

        snapshot = capture_columns(combinations, include_shear=True)
    else:
        snapshot = capture(combinations)
    if snapshot["metadata"].get("model") != metadata["model"]:
        raise ValueError("ETABS contiene otro modelo; vuelva a importar el proyecto completo.")
    if snapshot.get("frames") != inputs.get("axes"):
        raise ValueError("Cambió la referencia de ejes; vuelva a importar el proyecto completo.")
    forces = snapshot["tables"]["col_esfuerzos"]
    if not forces or any(row.get("V2") is None or row.get("V3") is None for row in forces):
        raise ValueError("La captura no contiene V2/V3 completos; se conserva el proyecto anterior.")
    context = snapshot["shear_capture"]
    context["model"] = metadata["model"]
    publish(project, {"elements/col_esfuerzos.csv": encode_csv(forces),
                      "elements/col_casos_cortante.csv": encode_csv(snapshot["tables"]["col_casos_cortante"]),
                      "elements/col_cortante_captura.json": encode_json(context)})
    return len(forces)
