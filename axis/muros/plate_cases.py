"""Placa general: todas las demandas simultáneas, propiedades reales y estados explícitos."""

import math
import itertools
import numpy as np
from axis.sections.geometry import stress_extremes
from axis.sections.surface import moment_capacity
from axis.sections.query_cache import prefetch_capacities
from axis.sections.load_state import solve_load
from axis.muros.plate_webs import check, status, verify_webs
from axis.muros.plate_accuracy import mesh_accuracy
from axis.muros.plate_axial import axial_checks
from axis.muros.design_envelope import evaluate_design_envelope
from axis.muros.boundaries import stress_boundary_required


def boundary_checks(engine, force, settings, nominal, bounds=None):
    section = engine.section
    if bounds is not None:
        if not bounds.get("complete"):
            return [check("Elementos de borde", None, note="Faltan extremos independientes completos para acotar esfuerzos.")], {}
        corners = itertools.product(*(bounds["ranges"][key] for key in ("P", "M2", "M3")))
        sigma_min = min(stress_extremes(section, *corner)[0] for corner in corners)
    else:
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
        limit = 0.20 * section.fc
        required = (stress_boundary_required(compression, limit, 0.15 * section.fc)
                    if settings.get("reinforcement_mode") == "design" else compression >= 0.15 * section.fc)
    detail = {"method": method, "requires": required, "sigma_compression_kg_cm2": compression, "c_nominal_cm": c, "limit": limit,
              "stress_on_kg_cm2": 0.20 * section.fc, "stress_off_kg_cm2": 0.15 * section.fc,
              "envelope": bounds is not None}
    if required and c is None:
        return [check("Longitud de borde", None, note="Compresión sin eje neutro finito; verificar confinamiento de la sección.")], detail
    if c is not None:
        angle = math.radians(nominal["normal_angle_deg"])
        depth = float(np.ptp(engine.vertices @ [math.cos(angle), math.sin(angle)]))
        detail.update(section_depth_cm=depth, length_c_half_cm=c / 2, length_c_minus_depth_cm=c - 0.1 * depth,
                      required_length_cm=max(c / 2, c - 0.1 * depth))
    if not required:
        return [check("Necesidad de borde", True, compression, limit, "kgf/cm²" if method == "ESFUERZO" else "cm")], detail
    length = detail["required_length_cm"]
    provision = settings.get("boundary", {})
    adopted = provision.get("length_cm")
    detail.update(required_length_cm=length, provided_length_cm=adopted)
    if settings.get("reinforcement_mode") == "design":
        detail["designed_length_cm"] = length
        return [check("Longitud de borde dimensionada", True, length, length, "cm",
                      "Longitud requerida calculada; el detallado se realiza después, como en el flujo original.")], detail
    return [
        check("Longitud de borde", adopted >= length if adopted is not None else None, length, adopted, "cm"),
        check(
            "Detallado de confinamiento y anclajes",
            None,
            note="El corte transversal no define anclajes, empalmes ni la disposición vertical de estribos.",
        ),
    ], detail


def verify_case(engine, force, settings, surface, cache, surface_accuracy=None, bounds=None):
    envelope = str(force.get("Step Type", "")).lower() in ("max", "min")
    if envelope and bounds and bounds.get("complete") and settings.get("reinforcement_mode") == "design":
        return evaluate_design_envelope(engine, force, settings, surface, cache, surface_accuracy, bounds, verify_case)
    row = {"force": dict(force), "checks": []}
    p, m2, m3 = (float(force[k]) for k in ("P", "M2", "M3"))
    checks = row["checks"]
    if envelope and bounds is None:
        bounds = dict(complete=False, ranges={}, method="Max/Min sin pareja disponible")
    row["scalar_bounds"] = bounds
    axial, row["axial"] = axial_checks(engine, force, settings, bounds)
    checks.extend(axial)
    nominal, ultimate = {}, {}
    if envelope:
        checks.append(check("Interacción PMM", None, note="Envolvente sin correlación; no se inventan signos ni simultaneidad."))
        checks.append(check("Agrietamiento", None, note="Requiere P y dirección de momento correlacionados."))
        checks.append(check("Compatibilidad a la demanda", None, note="No se obtiene c de un vector Max/Min no simultáneo."))
    else:
        flexural_checks(engine, force, settings, surface, cache, surface_accuracy, row)
        nominal = row.get("c_nominal", {})
    try:
        web_checks, row["webs"] = verify_webs(engine.section, force, settings, nominal.get("moment_tf_m"),
                                             engine.properties["area_cm2"], bounds)
        checks.extend(web_checks)
    except ValueError as exc:
        checks.append(check("Corte, refuerzo y juntas", None, note=str(exc)))
    try:
        boundary, row["boundary"] = boundary_checks(engine, force, settings, nominal, bounds)
        checks.extend(boundary)
    except ValueError as exc:
        checks.append(check("Elementos de borde", None, note=str(exc)))
    if abs(float(force.get("T", 0))) > 1e-6:
        torsion = check("Torsión", None, abs(force["T"]), unit="tf m", note="Fuera del alcance del diseño original de muros.")
        target = row.setdefault("additional_checks", []) if settings.get("reinforcement_mode") == "design" else checks
        target.append(torsion)
    row["state"] = status(checks)
    return row


def flexural_checks(engine, force, settings, surface, cache, surface_accuracy, row):
    p, m2, m3 = (float(force[k]) for k in ("P", "M2", "M3"))
    checks = row["checks"]
    try:
        ratio = surface.demand_ratio(p, m2, m3)
        row["radial_ratio"] = float(ratio) if math.isfinite(ratio) else None
        prefetch_capacities(engine, cache, [(p, m2, m3)])

        def capacity(ultimate):
            key = (p, round(math.atan2(m2, m3), 10), ultimate)
            if key not in cache:
                cache[key] = moment_capacity(engine, p, m2, m3, ultimate)
            return cache[key]

        nominal, ultimate = capacity(False), capacity(True)
        row.update(c_nominal=nominal, capacity_design=ultimate)
        accuracy_checks, row["mesh_accuracy"] = mesh_accuracy(engine, surface, force, ratio, ultimate, cache, surface_accuracy)
        checks.extend(accuracy_checks)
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
            row["cracking"] = dict(Mcr_tf_m=mcr, capacity_design_tf_m=ultimate["moment_tf_m"], area_cm2=engine.properties["area_cm2"],
                                   inertia_cm4=engine.properties["inertia_cm4"].tolist(), p_tf=p, method="21.9.6.5",
                                   sigma_axial_kg_cm2=p * 1000 / engine.properties["area_cm2"],
                                   fr_kg_cm2=2 * math.sqrt(engine.section.fc),
                                   section_modulus_cm3=100000 / unit_stress if unit_stress > 0 else None)
        else:
            checks.append(check("Agrietamiento", True, note="Sin flexión aplicada."))
        if force.get("design_envelope"):
            row["neutral_at_demand"] = dict(evaluated=False, reason="Subcombinación espectral de diseño; se proporciona c nominal compatible.")
            return
        row["neutral_at_demand"] = solve_load(engine, [p, m2, m3])
        load_state = row["neutral_at_demand"]
        checks.append(
            check(
                "Compatibilidad a la demanda",
                True if load_state["evaluated"] else None,
                note=load_state.get("reason", "Equilibrio no lineal convergente."),
            )
        )
    except ValueError as exc:
        checks.append(check("Capacidad y compatibilidad", None, note=str(exc)))
