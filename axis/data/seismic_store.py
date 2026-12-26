"""Publicación atómica de instantáneas y estados de generación sísmica."""

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile


def fingerprint(value):
    content = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8")
    return hashlib.sha256(content).hexdigest()


def save_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    handle, name = tempfile.mkstemp(prefix=".sismo-", dir=path.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(content)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def load_json(path):
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def output_folder(project):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    path = Path(project) / "results" / "sismo_estaticos_2026" / stamp
    path.mkdir(parents=True, exist_ok=False)
    return path


@contextmanager
def generation_lock(project):
    path = Path(project) / ".sismo-estaticos.lock"
    handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    os.close(handle)
    try:
        yield
    finally:
        path.unlink(missing_ok=True)
