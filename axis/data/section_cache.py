"""Caché de superficies, verificable por huella y escritura atómica; nunca almacena dictámenes."""
import hashlib
import json
import os
from pathlib import Path
import tempfile


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


class SurfaceStore:
    def __init__(self, directory):
        self.directory = Path(directory)

    def load(self, signature):
        try:
            record = json.loads((self.directory / (signature + ".json")).read_text(encoding="utf-8"))
            payload = record["payload"]
            if record["signature"] == signature and record["sha256"] == digest(payload):
                return payload
        except (OSError, ValueError, TypeError, KeyError):
            pass
        return None

    def save(self, signature, payload):
        record = {"signature": signature, "sha256": digest(payload), "payload": payload}
        self.directory.mkdir(parents=True, exist_ok=True)
        handle, name = tempfile.mkstemp(prefix=".surface-", dir=self.directory)
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                json.dump(record, stream, allow_nan=False)
            os.replace(name, self.directory / (signature + ".json"))
        finally:
            Path(name).unlink(missing_ok=True)
