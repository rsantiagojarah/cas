"""Persistencia coherente de columnas: rollback, huella de entradas y resultados guardados."""
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile

from axis.core.database import read_csv, read_json
from axis.data.json_values import serializable
from axis.columnas.limits import CALCULATION_VERSION


INPUTS = ("col_props", "col_esfuerzos", "col_story_forces", "col_drifts", "col_alturas", "col_factor_r", "col_asignaciones", "col_casos_bd")


def encode_json(value):
    return (json.dumps(serializable(value), ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def encode_csv(rows):
    fields = list(dict.fromkeys(name for row in rows for name in row))
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def publish(project, files):
    project = Path(project).resolve()
    project.mkdir(parents=True, exist_ok=True)
    lock = project / ".columnas.lock"
    descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.close(descriptor)
    originals, completed, temporary = {}, [], []
    recovery_failed = False
    try:
        for name, content in files.items():
            path = (project / name).resolve()
            if not path.is_relative_to(project):
                raise ValueError("Ruta fuera del proyecto.")
            originals[path] = path.read_bytes() if path.exists() else None
            path.parent.mkdir(parents=True, exist_ok=True)
            handle, filename = tempfile.mkstemp(prefix=".columnas-", dir=path.parent)
            temporary.append(Path(filename))
            with os.fdopen(handle, "wb") as stream:
                stream.write(content)
        for (name, content), source in zip(files.items(), temporary):
            target = project / name
            os.replace(source, target)
            completed.append(target)
    except BaseException:
        try:
            for path in reversed(completed):
                original = originals[path.resolve()]
                if original is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_bytes(original)
        except BaseException as exc:
            recovery_failed = True
            raise RuntimeError("No se pudo restaurar la escritura; columnas queda bloqueado para impedir datos parciales.") from exc
        raise
    finally:
        for path in temporary:
            path.unlink(missing_ok=True)
        if not recovery_failed:
            lock.unlink(missing_ok=True)


def read_inputs(project):
    project = Path(project)
    if (project / ".columnas.lock").exists():
        raise ValueError("Hay una escritura de columnas en curso o interrumpida; no se consumen datos parciales.")
    result = {name: read_csv(project, name) for name in INPUTS}
    result["diagramas"] = read_json(project, "diagramas.json") or {}
    result["cad_source"] = read_json(project, "col_cad.json") or {}
    result["fibers"] = read_json(project, "col_fibers.json") or {}
    result["axes"] = read_json(project, "col_ejes.json") or {}
    result["import"] = read_json(project, "col_import.json") or {}
    result["bd"] = read_json(project, "col_bd.json") or {}
    shear = read_json(project, "col_cortante.json")
    if shear:
        result["shear"] = shear
    capture = read_json(project, "col_cortante_captura.json")
    if capture:
        result["shear_capture"] = capture
        result["col_casos_cortante"] = read_csv(project, "col_casos_cortante")
    return result


def fingerprint(inputs):
    return hashlib.sha256(json.dumps(inputs, ensure_ascii=False, sort_keys=True, allow_nan=False).encode("utf-8")).hexdigest()


def load_design(project):
    path = Path(project) / "results" / "columnas" / "diseno.json"
    if not path.exists():
        raise ValueError("Sin diseño guardado verificable. Ejecute cas columna diseno.")
    data = json.loads(path.read_text(encoding="utf-8"))
    if (data.get("schema_version") != 1 or data.get("calculation_version") != CALCULATION_VERSION
            or data.get("inputs_hash") != fingerprint(read_inputs(project))):
        raise ValueError("Los datos cambiaron o el resultado es antiguo. Ejecute cas columna diseno.")
    if data.get("inputs", {}).get("shear"):
        from axis.columnas.shear_config import SHEAR_VERSION

        if data.get("shear_calculation_version") != SHEAR_VERSION:
            raise ValueError("Falta un cálculo transversal vigente. Ejecute cas columna diseno.")
    return data
