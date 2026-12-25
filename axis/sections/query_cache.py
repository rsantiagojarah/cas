"""Preparación por lotes de consultas únicas; conserva el contrato de caché existente."""
import math
from axis.sections.backend import capacity_result


def prefetch_capacities(engine, cache, forces):
    requests = [(p, m2, m3, ultimate) for p, m2, m3 in forces for ultimate in (False, True)]
    prefetch_requests(engine, cache, requests)


def prefetch_requests(engine, cache, requests):
    if getattr(engine, "native", None) is None:
        return
    missing = {}
    for p, m2, m3, ultimate in requests:
        direction = round(math.atan2(m2, m3), 10)
        key = (p, direction, ultimate)
        if key not in cache:
            missing.setdefault(key, (p, m2, m3, ultimate))
    if not missing:
        return
    values = engine.native.capacity_results(list(missing.values()), 24)
    for key, (value, error) in zip(missing, values):
        if error is None:
            cache[key] = capacity_result(value)
