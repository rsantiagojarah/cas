"""Persistencia de la configuración guiada; conserva el original y detecta cambios concurrentes."""

import json
import os
from pathlib import Path
import tempfile
from uuid import uuid4

from axis.data.plate_config import read_config, validate_config


def load_setup(path):
    path = Path(path).resolve()
    original = path.read_bytes()
    config, _ = read_config(path)
    if path.read_bytes() != original:
        raise ValueError("La configuración cambió mientras se leía; vuelva a abrir el editor.")
    return config, original


def save_setup(path, config, *, original=None):
    path = Path(path).resolve()
    validate_config(config)
    content = (json.dumps(config, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    backup = None
    if original is None:
        if path.exists():
            raise FileExistsError(f"La configuración ya existe: {path}")
    else:
        if path.read_bytes() != original:
            raise ValueError("La configuración fue modificada por otro proceso; no se sobrescribe.")
        backup = path.with_name(f"{path.name}.bak-{uuid4().hex[:12]}")
        with backup.open("xb") as stream:
            stream.write(original)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
        if original is None:
            # El enlace publica el archivo completo y falla si alguien creó el destino.
            os.link(temporary, path)
        else:
            if path.read_bytes() != original:
                raise ValueError("La configuración cambió antes de guardar; se conserva el archivo actual.")
            os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return backup
