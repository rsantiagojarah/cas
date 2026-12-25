"""Carga diferida del acelerador opcional; el contrato público conserva el motor de referencia."""
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from importlib import import_module
import numpy as np

_BACKEND = ContextVar("cas_fiber_backend", default="auto")


@lru_cache(maxsize=1)
def _extension():
    try:
        module = import_module("cas_fibers_native")
    except ModuleNotFoundError as exc:
        if exc.name != "cas_fibers_native":
            raise
        return None
    if (getattr(module, "API_VERSION", None) != 1 or
            getattr(module, "ALGORITHM_VERSION", None) != "whitney-e060-v1" or not hasattr(module, "chord_errors") or
            not hasattr(module.NativeSection, "capacity_results") or not hasattr(module.NativeSection, "axials")):
        raise RuntimeError("Extensión Rust incompatible; reinstale cas-fibers-native.")
    return module


def native_module(backend=None):
    backend = backend or _BACKEND.get()
    if backend not in ("auto", "python", "rust"):
        raise ValueError("Motor de fibras desconocido: use auto, python o rust.")
    if backend == "python":
        return None
    module = _extension()
    if module is None and backend == "rust":
        raise RuntimeError("Motor Rust no instalado; consulte docs/motor-rust.md.")
    return module


@contextmanager
def use_backend(name):
    """Selección explícita para comparativas y consumidores; no cambia el entorno global."""
    if name not in ("auto", "python", "rust"):
        raise ValueError("Motor de fibras desconocido.")
    token = _BACKEND.set(name)
    try:
        yield
    finally:
        _BACKEND.reset(token)


def create_native(engine, backend=None):
    module = native_module(backend)
    if module is None:
        return None
    bars = np.column_stack((engine.positions, engine.areas, engine.radii))
    section = engine.section
    return module.NativeSection(engine.triangles.tolist(), engine.vertices.tolist(), bars.tolist(),
                                section.fc, section.fy, section.es, engine.beta, engine.properties["area_cm2"])


def state_result(value):
    vector, nominal, phi, c, angle, tension = value
    return dict(vector=np.asarray(vector), nominal=np.asarray(nominal), phi=phi, c_cm=c,
                normal_angle_deg=angle, epsilon_t=tension)


def capacity_result(value):
    c, angle, moment, phi = value
    if moment is None:
        return dict(c_cm=None, normal_angle_deg=None, moment_tf_m=None,
                    reason="Carga axial sin dirección de flexión; c finito no es único.")
    return dict(c_cm=c, normal_angle_deg=angle, moment_tf_m=moment, phi=phi)
