"""Placa general: todas las demandas simultáneas, propiedades reales y estados explícitos."""

import math
import numpy as np
from axis.sections.geometry import stress_extremes
from axis.sections.surface import moment_capacity
from axis.sections.load_state import solve_load
from axis.muros.plate_webs import check, status, verify_webs


def boundary_checks(engine, force, settings, nominal):
    section = engine.section
    sigma_min, _ = stress_extremes(section, force["P"], force["M2"], force["M3"])
    compression = max(0, -sigma_min)
    c = nominal.get("c_cm")
    method = settings.get("boundary_method", "ESFUERZO")
    if method not in ("ESFUERZO", "DEFORMACION"):
        raise ValueError("Método de borde desconocido.")
    if method == "DEFORMACION":
        delta, height = settings.get("delta_u_cm"), settings["total_height_cm"]
        if delta is None or delta <= 0 or c is None:
            return [check("Borde por deformación", None, note="Falta delta_u global o c nominal compatible.")], {}
        angle = math.radians(nominal["normal_angle_deg"])
        depth = float(np.ptp(engine.vertices @ [math.cos(angle), math.sin(angle)]))
        limit = depth / (600 * max(delta / height, 0.005))
        required = c >= limit
    else:
        required = compression >= 0.15 * section.fc  # Conservative in the 0.15..0.20 hysteresis band.
        limit = 0.20 * section.fc
    detail = {"method": method, "requires": required, "sigma_compression_kg_cm2": compression, "c_nominal_cm": c, "limit": limit}
    if required and c is None:
        return [check("Longitud de borde", None, note="Compresión sin eje neutro finito; verificar confinamiento de la sección.")], detail
    if not required:
        return [check("Necesidad de borde", True, compression, limit, "kgf/cm²" if method == "ESFUERZO" else "cm")], detail
    angle = math.radians(nominal["normal_angle_deg"])
    depth = float(np.ptp(engine.vertices @ [math.cos(angle), math.sin(angle)]))
    length = max(c / 2, c - 0.1 * depth)
    provision = settings.get("boundary", {})
    adopted = provision.get("length_cm")
    detail.update(required_length_cm=length, provided_length_cm=adopted)
    return [
        check("Longitud de borde", adopted >= length if adopted is not None else None, length, adopted, "cm"),
        check(
            "Detallado de confinamiento y anclajes",
            None,
            note="El corte transversal no define anclajes, empalmes ni la disposición vertical de estribos.",
        ),
    ], detail


def verify_case(engine, force, settings, surface, cache):
    row = {"force": dict(force), "checks": []}
    p, m2, m3 = (float(force[k]) for k in ("P", "M2", "M3"))
    checks = row["checks"]
    if p < -engine.axial_cap - 1e-8 or p > 0.90 * engine.pt + 1e-8:
        checks.append(check("Dominio axial de diseño", False, p, [-engine.axial_cap, 0.90 * engine.pt], "tf"))
    if str(force.get("Step Type", "")).lower() in ("max", "min"):
        checks.append(check("Interacción PMM", None, note="Envolvente sin correlación; no se inventan signos ni simultaneidad."))
        row["state"] = status(checks)
        return row
    try:
        ratio = surface.demand_ratio(p, m2, m3)
        row["radial_ratio"] = float(ratio) if math.isfinite(ratio) else None

        def capacity(ultimate):
            key = (p, round(math.atan2(m2, m3), 10), ultimate)
            if key not in cache:
                cache[key] = moment_capacity(engine, p, m2, m3, ultimate)
            return cache[key]

        nominal, ultimate = capacity(False), capacity(True)
        row.update(c_nominal=nominal, capacity_design=ultimate)
        magnitude = math.hypot(m2, m3)
        exact = magnitude <= ultimate["moment_tf_m"] * (1 + 1e-8) if ultimate["moment_tf_m"] is not None else ratio <= 1 + 1e-8
        sampled = ratio <= 1 + 1e-8
        decision = exact if exact == sampled or not exact else None
        checks.append(
            check(
                "Interacción PMM",
                decision,
                magnitude,
                ultimate["moment_tf_m"],
                "tf m",
                "D/C radial de superficie y capacidad a P constante; refinar si difieren en aprobación.",
            )
        )
        if magnitude > 1e-10:
            _, unit_stress = stress_extremes(engine.section, 0, m2 / magnitude, m3 / magnitude)
            mcr = (
                max(0, (2 * math.sqrt(engine.section.fc) - p * 1000 / engine.properties["area_cm2"]) / unit_stress)
                if unit_stress > 0
                else 0
            )
            checks.append(check("Agrietamiento", ultimate["moment_tf_m"] >= mcr, mcr, ultimate["moment_tf_m"], "tf m"))
        else:
            checks.append(check("Agrietamiento", True, note="Sin flexión aplicada."))
        row["neutral_at_demand"] = solve_load(engine, [p, m2, m3])
        load_state = row["neutral_at_demand"]
        checks.append(
            check(
                "Compatibilidad a la demanda",
                True if load_state["evaluated"] else None,
                note=load_state.get("reason", "Equilibrio no lineal convergente."),
            )
        )
        web_checks, row["webs"] = verify_webs(engine.section, force, settings, nominal["moment_tf_m"], engine.properties["area_cm2"])
        checks.extend(web_checks)
        boundary, row["boundary"] = boundary_checks(engine, force, settings, nominal)
        checks.extend(boundary)
    except ValueError as exc:
        checks.append(check("Capacidad y compatibilidad", None, note=str(exc)))
    if abs(float(force.get("T", 0))) > 1e-9:
        checks.append(
            check("Torsión", None, abs(force["T"]), unit="tf m", note="El motor de muros existente no verifica interacción con torsión.")
        )
    row["state"] = status(checks)
    return row
