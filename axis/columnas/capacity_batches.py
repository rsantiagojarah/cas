"""Planifica consultas únicas por tipo; cada error mantiene su evaluación individual."""
from axis.columnas.axes import diagram_force
from axis.columnas.demands import design_vectors, envelope_key
from axis.columnas.validation import is_pending
import math
from axis.sections.query_cache import prefetch_requests


def prepare_capacities(forces, assignments, groups, bundles):
    queries, processed = {}, set()
    for row in forces:
        if is_pending(row) or row.get("Estado") == "NO CUMPLE":
            continue
        matches = assignments.get(str(row.get("Unique_Name", "")).strip().upper(), [])
        if len(matches) != 1:
            continue
        assignment = matches[0]
        name = str(assignment.get("Diagrama_Ultimo") or assignment.get("Diagrama_Nominal") or "").strip()
        bundle = bundles.get(name)
        if not bundle or bundle.get("error") or getattr(bundle["engine"], "native", None) is None:
            continue
        identity = (name, envelope_key(row))
        if str(row.get("Step_Type", "")).strip().upper() in {"MAX", "MIN"}:
            if identity in processed:
                continue
            processed.add(identity)
        try:
            vectors, _ = design_vectors(row, forces, groups=groups)
            for vector in vectors:
                p, m2, m3 = diagram_force(assignment, *vector)
                if -bundle["engine"].axial_cap <= p <= 0.90*bundle["engine"].pt:
                    queries.setdefault(name, {}).setdefault((p, m2, m3), None)
        except (ValueError, TypeError, KeyError):
            continue
    for name, values in queries.items():
        bundle = bundles[name]
        requests = []
        for p, m2, m3 in values:
            requests.extend((p, m2, m3, ultimate) for ultimate in (False, True))
            try:
                ratio = bundle["surface"].demand_ratio(p, m2, m3)
                if math.isfinite(ratio) and ratio > 1e-12 and math.hypot(m2, m3) >= 1e-10:
                    requests.append((p*(1/ratio), m2, m3, True))
            except ValueError:
                continue
        prefetch_requests(bundle["engine"], bundle["capacity_cache"], requests)
