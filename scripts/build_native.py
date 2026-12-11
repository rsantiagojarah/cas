"""Compila e instala el acelerador en el mismo intérprete que ejecuta este comando."""
from pathlib import Path
import subprocess
import sys


def main():
    root = Path(__file__).resolve().parents[1]
    manifest = root / "native" / "fibers" / "Cargo.toml"
    wheels = manifest.parent / "target" / "wheels"
    subprocess.run([sys.executable, "-m", "maturin", "build", "--release", "--locked", "--manifest-path", str(manifest),
                    "--interpreter", sys.executable, "--out", str(wheels)], cwd=root, check=True)
    wheel = max(wheels.glob("cas_fibers_native-*.whl"), key=lambda p: p.stat().st_mtime_ns)
    subprocess.run([sys.executable, "-m", "pip", "install", "--force-reinstall", "--no-deps", str(wheel)], check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
