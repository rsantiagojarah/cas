"""Verifica CAS en un workspace temporal, sin conectar modelos de ETABS o CAD."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.architecture import check


def main():
    errors = check(ROOT)
    if errors:
        print("\n".join(errors))
        return 1
    print("Arquitectura: correcta", flush=True)
    environment = dict(
        os.environ,
        PYTHONPATH=str(ROOT),
        MPLBACKEND="Agg",
        CAS_OFFLINE_TESTS="1",
        CAS_DISABLED_FEATURES="",
        PYTHONDONTWRITEBYTECODE="1",
    )
    with tempfile.TemporaryDirectory(prefix="cas-verification-") as workspace:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", str(ROOT / "tests"), "-q", "--tb=short"],
            cwd=workspace,
            env=environment,
        )
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
