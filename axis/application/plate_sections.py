"""Composición y caché geométrica del cálculo de secciones; importadores sustituibles."""

from dataclasses import asdict
import hashlib
import json
from axis.sections.fibers import FiberSection
from axis.sections.surface import generate_surface
from axis.interaction import InteractionSurface


def build_sections(config, base, importer):
    bundles, cache = {}, {}
    options = config.get("analysis", {})
    for name, definition in config["sections"].items():
        try:
            section, provenance = importer(name, definition, base)
            payload = asdict(section)
            signature = {**payload, "name": "", "analysis": options}
            key = hashlib.sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()
            if key not in cache:
                engine = FiberSection(section, float(options.get("fiber_size_cm", 10)))
                angles, stations = options.get("angles", 24), options.get("stations", 31)
                nominal = generate_surface(engine, angles, stations, False)
                ultimate = generate_surface(engine, angles, stations, True)
                cache[key] = {
                    "engine": engine,
                    "nominal": nominal,
                    "ultimate": ultimate,
                    "surface": InteractionSurface(ultimate),
                    "capacity_cache": {},
                }
            bundles[name] = {
                **cache[key],
                "definition": payload,
                "cad": provenance,
                "signature": key,
                "properties": cache[key]["engine"].properties,
            }
        except (ValueError, KeyError, TypeError, OSError) as exc:
            bundles[name] = {"error": str(exc)}
    return bundles
