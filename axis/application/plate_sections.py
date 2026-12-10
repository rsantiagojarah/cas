"""Composición y caché geométrica del cálculo de secciones; importadores sustituibles."""

from dataclasses import asdict
from collections import OrderedDict
import hashlib
import json
from axis.sections.fibers import FiberSection
from axis.sections.refinement import refine_surface
from axis.interaction import InteractionSurface
from axis.data.cad_layers import selection_conflicts

_GEOMETRY_CACHE = OrderedDict()


def build_sections(config, base, importer):
    bundles, cache = {}, {}
    options = config.get("analysis", {})
    conflicts = selection_conflicts(config["sections"], base)
    for name, definition in config["sections"].items():
        try:
            if name in conflicts:
                raise ValueError(conflicts[name])
            section, provenance = importer(name, definition, base)
            payload = asdict(section)
            signature = {**payload, "name": "", "analysis": options}
            key = hashlib.sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()
            # CAD is always read/validated before lookup; geometry, steel, materials and policy invalidate the bounded cache.
            if key not in cache and key in _GEOMETRY_CACHE:
                cache[key] = _GEOMETRY_CACHE[key]
                _GEOMETRY_CACHE.move_to_end(key)
            if key not in cache:
                engine = FiberSection(section, float(options.get("fiber_size_cm", 10)))
                angles, stations = options.get("angles", 24), options.get("stations", 31)
                refinement = {key: options[key] for key in ("max_angles", "max_stations", "max_refinements") if key in options}
                tolerance = float(options.get("surface_tolerance", 0.01))
                nominal_result = refine_surface(engine, angles, stations, False, tolerance=tolerance, **refinement)
                ultimate_result = refine_surface(engine, angles, stations, True, tolerance=tolerance, **refinement)
                nominal, ultimate = nominal_result["points"], ultimate_result["points"]
                cache[key] = {
                    "engine": engine,
                    "nominal": nominal,
                    "ultimate": ultimate,
                    "surface": InteractionSurface(ultimate),
                    "surface_accuracy": {"nominal": nominal_result["convergence"], "ultimate": ultimate_result["convergence"]},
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
                "properties": cache[key]["engine"].properties,
            }
        except (ValueError, KeyError, TypeError, OSError) as exc:
            bundles[name] = {"error": str(exc)}
    return bundles
