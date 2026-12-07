"""Verificaciones de almas con acero adoptado fijo; reutiliza reglas de muros existentes."""

import math
from axis.muros.models import WallGeometry, WallMaterials, WallLoads, Reinforcement, FlexureResult
from axis.muros.checks import verify_thickness, minimum_reinforcement_check, compression_capacity
from axis.muros.shear import design_shear
from axis.muros.joints import verify_joint


def check(name, ok, demand=None, capacity=None, unit="", note=""):
    return {
        "name": name,
        "state": "SIN VERIFICAR" if ok is None else ("CUMPLE" if ok else "NO CUMPLE"),
        "demand": demand,
        "capacity": capacity,
        "unit": unit,
        "note": note,
    }


def status(checks):
    states = {item["state"] for item in checks}
    return "NO CUMPLE" if "NO CUMPLE" in states else ("SIN VERIFICAR" if "SIN VERIFICAR" in states else "CUMPLE")


def verify_webs(section, force, settings, moment_nominal, area):
    results, details, covered = [], [], set()
    for web in settings.get("webs", []):
        axis = int(web["axis"])
        if axis not in (2, 3) or axis in covered:
            raise ValueError("Defina como máximo un alma efectiva por dirección local 2/3.")
        covered.add(axis)
        length, thickness = float(web["length_cm"]), float(web["thickness_cm"])
        if not all(math.isfinite(v) and v > 0 for v in (length, thickness)) or length * thickness > area * (1 + 1e-8):
            raise ValueError("Área de alma inválida o mayor que el área real de la sección.")
        geo = WallGeometry(settings["height_cm"], length, thickness, bool(settings.get("basement", False)))
        mat = WallMaterials(section.fc, section.fy, float(settings.get("fyt", section.fy)))
        p, v = float(force["P"]) * 1000, float(force[f"V{axis}"]) * 1000
        moment = float(force["M3" if axis == 2 else "M2"]) * 100000
        loads = WallLoads(p, v, moment, Mn_manual=moment_nominal * 100000 if moment_nominal is not None else None)
        horizontal = web.get("horizontal")
        if horizontal:
            diameter, spacing, layers = (float(horizontal[k]) for k in ("diameter_mm", "spacing_cm", "layers"))
            if not all(math.isfinite(x) and x > 0 for x in (diameter, spacing, layers)) or layers != int(layers):
                raise ValueError("Acero horizontal: diámetro, separación y capas inválidos.")
            rh = math.pi * (diameter / 10) ** 2 / 4 * layers / (thickness * spacing)
        else:
            rh, spacing, layers = 0.0, None, None
        handles = web.get("vertical_bar_handles")
        bars = [b for b in section.bars if b.tag in handles] if handles is not None else [b for b in section.bars if b.role == "web_bars"]
        if handles is not None and len(bars) != len(set(handles)):
            raise ValueError("Handles de acero vertical inexistentes o duplicados.")
        if handles is None and len(settings.get("webs", [])) > 1:
            bars = []  # Do not count the same distributed bars in both webs.
        rv = sum(b.area for b in bars) / geo.Acw if bars else None
        minimum = minimum_reinforcement_check(geo, mat, loads, rh, settings["remaining_height_cm"])
        factor = (
            max(1.0, min(float(settings.get("R", 6)), moment_nominal / max(math.hypot(force["M2"], force["M3"]), 1e-12)))
            if moment_nominal
            else 1.0
        )
        if not 1 <= float(settings.get("R", 6)):
            raise ValueError("R no puede ser menor que uno.")
        flexure = FlexureResult((moment_nominal or 0) * 100000, abs(moment), False)
        shear, required = design_shear(
            geo,
            mat,
            loads,
            Reinforcement(rh, rv or 0),
            flexure,
            R=settings.get("R", 6),
            vu_cap_demand=abs(v) * factor,
            hm_for_Vc=settings["remaining_height_cm"],
            vu_for_min_steel=abs(v),
        )
        vn = shear.Vc + geo.Acw * rh * mat.fyt
        prefix = f"Alma {axis}: "
        ok, message = verify_thickness(geo)
        results.extend(
            [
                check(prefix + "espesor", ok, thickness, max(20 if geo.is_basement else 15, geo.hm / 25), "cm", message),
                check(prefix + "cuantía horizontal", rh >= minimum["rho_h_min"] if horizontal else None, rh, minimum["rho_h_min"]),
                check(
                    prefix + "cuantía vertical distribuida",
                    rv >= minimum["rho_v_min"] if rv is not None else None,
                    rv,
                    minimum["rho_v_min"],
                ),
                check(
                    prefix + "espaciamiento horizontal",
                    spacing <= min(3 * thickness, 40) if horizontal else None,
                    spacing,
                    min(3 * thickness, 40),
                    "cm",
                ),
                check(prefix + "dos cortinas horizontales", layers >= 2 if horizontal else None, layers, 2),
                check(
                    prefix + "corte amplificado",
                    0.85 * vn >= shear.Vu_cap * (1 - 1e-9) if horizontal else None,
                    shear.Vu_cap,
                    0.85 * vn,
                    "kgf",
                ),
                check(prefix + "límite Vn", vn <= 2.6 * mat.sqrt_fc * geo.Acw, vn, 2.6 * mat.sqrt_fc * geo.Acw, "kgf"),
            ]
        )
        if bars:
            along = sorted(set(round(b.x if axis == 2 else b.y, 6) for b in bars))
            transverse = set(round(b.y if axis == 2 else b.x, 6) for b in bars)
            gap = max((b - a for a, b in zip(along, along[1:])), default=length)
            results.extend(
                [
                    check(prefix + "espaciamiento vertical", gap <= min(3 * thickness, 40), gap, min(3 * thickness, 40), "cm"),
                    check(prefix + "dos cortinas verticales", len(transverse) >= 2, len(transverse), 2),
                ]
            )
        joint_area = settings.get("joint_Av_cm2")
        if joint_area is None:
            results.append(
                check(prefix + "junta", None, note="Indique acero continuo que cruza la junta; no se supone anclaje de todas las barras.")
            )
        else:
            joint = verify_joint(
                geo, mat, loads, abs(v), float(joint_area), float(settings.get("joint_mu", 1)), float(settings.get("joint_normal_kg", 0))
            )
            results.append(check(prefix + "junta", joint.ok, abs(v), joint.phi_Vn_joint, "kgf"))
        if abs(force["M2"]) + abs(force["M3"]) < 1e-10 and p < 0:
            capacity = compression_capacity(geo, mat, float(settings.get("k_buckling", 1)))
            results.append(check(prefix + "compresión auxiliar", -p <= capacity, -p, capacity, "kgf"))
        details.append(
            {
                "axis": axis,
                "Acw_cm2": geo.Acw,
                "rho_h_adopted": rh,
                "rho_v_adopted": rv,
                "rho_h_required": required.rho_h,
                "rho_v_required": required.rho_v,
                "factor_capacity": factor,
                "Vc_kg": shear.Vc,
                "Vs_adopted_kg": vn - shear.Vc,
                "phi_Vn_kg": 0.85 * vn,
            }
        )
    if not covered:
        results.append(check("Almas efectivas", None, note="Declare las dimensiones y el acero de cada dirección resistente."))
    for axis in (2, 3):
        if abs(force[f"V{axis}"]) > 1e-9 and axis not in covered:
            results.append(check(f"Corte V{axis}", None, note="Dirección de corte sin alma efectiva definida."))
    return results, details
