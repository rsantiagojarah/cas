"""Constructor compartido de superficies por fibras y caché geométrica; importadores sustituibles."""

from dataclasses import asdict
from collections import OrderedDict
import hashlib
import json
import math
from axis.sections.fibers import FiberSection
from axis.sections.refinement import refine_surface
from axis.interaction import InteractionSurface
from axis.data.cad_layers import selection_conflicts
from axis.sections.backend import native_module

_GEOMETRY_CACHE = OrderedDict()
SURFACE_ALGORITHM = "whitney-e060-v2"


def clear_runtime_cache():
    """Descarta solo objetos en memoria para mediciones o cambios explícitos de backend."""
    _GEOMETRY_CACHE.clear()


def build_sections(config, base, importer, *, store=None):
    bundles, cache = {}, {}
    options = config.get("analysis", {})
    conflicts = selection_conflicts(config["sections"], base)
    for name, definition in config["sections"].items():
        try:
            if name in conflicts:
                raise ValueError(conflicts[name])
            section, provenance = importer(name, definition, base)
            payload = asdict(section)
            backend = "rust" if native_module() is not None else "python"
            signature = {**payload, "name": "", "analysis": options, "algorithm": SURFACE_ALGORITHM, "backend": backend}
            key = hashlib.sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()
            # CAD is always read/validated before lookup; geometry, steel, materials and policy invalidate the bounded cache.
            if key not in cache and key in _GEOMETRY_CACHE:
                cache[key] = _GEOMETRY_CACHE[key]
                _GEOMETRY_CACHE.move_to_end(key)
                if store is not None and store.load(key) is None:
                    store.save(key, {field: cache[key][field] for field in ("nominal", "ultimate", "surface_accuracy")})
            if key not in cache:
                engine = FiberSection(section, float(options.get("fiber_size_cm", 10)))
                saved = store.load(key) if store is not None else None
                angles, stations = options.get("angles", 24), options.get("stations", 31)
                refinement = {key: options[key] for key in ("max_angles", "max_stations", "max_refinements") if key in options}
                tolerance = float(options.get("surface_tolerance", 0.01))
                if saved is not None:
                    try:
                        for kind in ("nominal", "ultimate"):
                            meta = saved["surface_accuracy"][kind]
                            error = meta["estimated_relative_error"]
                            if (not meta["converged"] or meta["tolerance"] != tolerance or
                                    not isinstance(error, (int, float)) or not math.isfinite(error) or error > tolerance):
                                raise ValueError("Caché sin precisión comprobada.")
                            bounds = InteractionSurface(saved[kind]).p_bounds()
                            expected = (-engine.p0, engine.pt) if kind == "nominal" else (-engine.axial_cap, 0.90*engine.pt)
                            if any(not math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-8) for a, b in zip(bounds, expected)):
                                raise ValueError("Extremos axiales incompatibles en caché.")
                    except (ValueError, TypeError, KeyError):
                        saved = None
                if saved is None:
                    nominal_result = refine_surface(engine, angles, stations, False, tolerance=tolerance, **refinement)
                    ultimate_result = refine_surface(engine, angles, stations, True, tolerance=tolerance, **refinement)
                    saved = {"nominal": nominal_result["points"], "ultimate": ultimate_result["points"],
                             "surface_accuracy": {"nominal": nominal_result["convergence"], "ultimate": ultimate_result["convergence"]}}
                    if store is not None and all(saved["surface_accuracy"][k]["converged"] for k in ("nominal", "ultimate")):
                        store.save(key, saved)
                cache[key] = {
                    "engine": engine,
                    **saved,
                    "surface": InteractionSurface(saved["ultimate"]),
                }
                _GEOMETRY_CACHE[key] = cache[key]
                if len(_GEOMETRY_CACHE) > 8:
                    _GEOMETRY_CACHE.popitem(last=False)
            bundles[name] = {
                **cache[key],
                "capacity_cache": {},
                "definition": payload,
                "cad": provenance,
                "signature": key,
                "algorithm": SURFACE_ALGORITHM,
                "backend": backend,
                "properties": cache[key]["engine"].properties,
            }
        except (ValueError, KeyError, TypeError, OSError) as exc:
            bundles[name] = {"error": str(exc)}
    return bundles
