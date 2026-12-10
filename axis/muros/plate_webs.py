"""Flujo original de cantidades, corte y juntas; conserva el acero CAD para PMM."""

import math
from axis.muros.models import WallGeometry, WallMaterials, WallLoads, Reinforcement, FlexureResult
from axis.muros.checks import verify_thickness, minimum_reinforcement_check, thickness_limits
from axis.muros.shear import design_shear
from axis.muros.joints import verify_joint, design_joint
from axis.muros.plate_status import check, status
from axis.muros.plate_provisions import reinforcement
from axis.muros.plate_envelopes import scalar_force
from axis.muros.constants import RNE as C


def verify_webs(section, force, settings, moment_nominal, area, bounds=None):
    results, details, covered = [], [], set()
    scalar = scalar_force(force, bounds)
    design = settings.get("reinforcement_mode", "verify") == "design"
    if settings.get("reinforcement_mode", "verify") not in ("design", "verify"):
        raise ValueError("reinforcement_mode debe ser design (cantidades) o verify (armado adoptado).")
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
        rh, rv, provisions = reinforcement(section, web, len(settings["webs"]))
        prefix = f"Alma {axis}: "
        ok, message = verify_thickness(geo)
        limits = thickness_limits(geo)
        results.append(check(prefix + "espesor", ok, thickness, limits["minimum_cm"], "cm", message))
        results.extend(item for item in provisions if not design or item["state"] != "SIN VERIFICAR")
        detail = dict(axis=axis, length_cm=length, thickness_cm=thickness, height_cm=geo.hm, Acw_cm2=geo.Acw,
                      fc_kg_cm2=mat.fc, fy_kg_cm2=mat.fy, fyt_kg_cm2=mat.fyt, rho_h_drawn=rh, rho_v_drawn=rv,
                      reinforcement_mode="design" if design else "verify", shear_known=scalar is not None)
        detail["thickness"] = limits
        details.append(detail)
        if scalar is None:
            for name in ("cuantía horizontal", "cuantía vertical distribuida", "corte amplificado", "límite Vn", "junta"):
                results.append(check(prefix + name, None, note="Faltan extremos Max y Min completos para una cota escalar."))
            continue
        p, v = float(scalar["P"]) * 1000, float(scalar[f"V{axis}"]) * 1000
        moment = float(force["M3" if axis == 2 else "M2"]) * 100000
        loads = WallLoads(p, v, moment, Mn_manual=moment_nominal * 100000 if moment_nominal is not None else None)
        minimum = minimum_reinforcement_check(geo, mat, loads, rh, settings["remaining_height_cm"])
        combo = str(force.get("Output Case", ""))
        r = settings.get("R_by_combination", {}).get(combo, settings.get("R"))
        if r is not None and (not math.isfinite(float(r)) or float(r) < 1):
            raise ValueError("R debe ser finito y no menor que uno.")
        capacity_cases = settings.get("capacity_combinations")
        active = settings.get("capacity_active_axes", {}).get(axis, True)
        capacity_case = capacity_cases is None or combo in capacity_cases
        amplification = capacity_case and active and not geo.is_basement
        bounded_amplification = amplification and (bounds is not None or moment_nominal is None)
        known = not amplification or r is not None or moment_nominal is not None
        unrestricted = 1.0
        if capacity_case:
            if bounds is None and moment_nominal is not None:
                ratio = moment_nominal / max(math.hypot(force["M2"], force["M3"]), 1e-12)
                unrestricted = max(1.0, min(float(r), ratio) if r is not None else ratio)
            elif r is not None:
                unrestricted = float(r)
        factor = unrestricted if amplification else 1.0
        flexure = FlexureResult((moment_nominal or 0) * 100000, abs(moment), False)
        shear, required = design_shear(
            geo, mat, loads, Reinforcement(rh if rh is not None else minimum["rho_h_min"], rv or 0), flexure,
            R=float(r) if r is not None else None, vu_cap_demand=abs(v) * factor,
            hm_for_Vc=settings["remaining_height_cm"], vu_for_min_steel=abs(v),
        )
        adopted_h = required.rho_h if design else (rh or 0)
        adopted_v = max(required.rho_v, rv or 0) if design else rv
        minimum = minimum_reinforcement_check(geo, mat, loads, adopted_h, settings["remaining_height_cm"])
        vc, vs = shear.Vc, geo.Acw * adopted_h * mat.fyt
        vn = vc + vs
        cut_ok = C.PHI_SHEAR * vn >= shear.Vu_cap * (1 - 1e-9)
        limit_ok = vn <= C.SHEAR_COEF_2 * mat.sqrt_fc * geo.Acw
        # Una cota superior que no pasa no demuestra que la demanda real falle.
        if bounded_amplification and not cut_ok:
            cut_ok = None
        if (bounded_amplification and design and not limit_ok) or (not design and rh is None):
            limit_ok = None
        note = "Acero dimensionado; no modifica el dibujo ni la superficie de barras CAD." if design else "Acero adoptado fijo."
        results += [
            check(prefix + "cuantía horizontal", adopted_h >= minimum["rho_h_min"] if design or rh is not None else None,
                  adopted_h, minimum["rho_h_min"], note=note),
            check(prefix + "cuantía vertical distribuida", adopted_v >= minimum["rho_v_min"] if adopted_v is not None else None,
                  adopted_v, minimum["rho_v_min"], note=note),
            check(prefix + "corte amplificado", cut_ok if known and (design or rh is not None) else None,
                  shear.Vu_cap if known else None, C.PHI_SHEAR * vn if design or rh is not None else None, "kgf",
                  "Falta R o capacidad nominal para cuantificar la amplificación." if not known else
                  "Cota conservadora R·máx|V| para envolventes sin correlación." if bounds else note),
            check(prefix + "límite Vn", limit_ok,
                  vn, C.SHEAR_COEF_2 * mat.sqrt_fc * geo.Acw, "kgf"),
        ]
        joint_area = settings.get("joint_Av_cm2")
        normal = 0.0 if p > 0 else float(settings.get("joint_normal_kg", 0))
        joint = None
        if design and joint_area is None:
            joint = design_joint(geo, mat, loads, abs(v), Reinforcement(adopted_h, adopted_v or 0),
                                 mu=float(settings.get("joint_mu", 1)), Nu_kg=normal)
            adopted_v = max(adopted_v or 0, joint.Av / geo.Acw)
        elif joint_area is not None:
            joint = verify_joint(geo, mat, loads, abs(v), float(joint_area), float(settings.get("joint_mu", 1)), normal)
        if joint is None:
            results.append(check(prefix + "junta", None, note="Indique Av continuo o utilice reinforcement_mode=design para dimensionarlo."))
        else:
            results.append(check(prefix + "junta", joint.ok, abs(v), joint.phi_Vn_joint, "kgf",
                                 "Acero de junta dimensionado; requiere continuidad y anclaje en el detallado." if design else ""))
            detail["joint"] = dict(joint.details, Av_cm2=joint.Av, mu=joint.mu, phi_Vn_kg=joint.phi_Vn_joint,
                                   Vn_kg=joint.Vn_joint, state="CUMPLE" if joint.ok else "NO CUMPLE",
                                   source="dimensionado" if design and joint_area is None else "adoptado",
                                   contact_source=settings.get("joint_contact_source", "Compresión de contacto declarada; cero por defecto"))
        if design and (rv is None or rv < adopted_v - 1e-12):
            drawn_minimum = minimum_reinforcement_check(geo, mat, loads, rh, settings["remaining_height_cm"])["rho_v_min"]
            deficient = False if rv is not None and (bounds is None or rv < drawn_minimum) else None
            results.append(check(prefix + "acero vertical CAD frente al requerido", deficient,
                                 rv, adopted_v, note="Actualizar el acero distribuido del detalle y repetir PMM con el armado final."))
        elif design:
            results.append(check(prefix + "acero vertical CAD frente al requerido", True, rv, adopted_v))
        if design and rh is not None and rh < adopted_h - 1e-12:
            results.append(check(prefix + "acero horizontal adoptado frente al requerido",
                                 False if bounds is None or rh < minimum["rho_h_min"] else None, rh, adopted_h,
                                 note="La cantidad dimensionada supera el armado horizontal declarado."))
        detail.update(
            rho_h_adopted=adopted_h, rho_v_adopted=adopted_v, rho_h_required=required.rho_h,
            rho_v_required=max(required.rho_v, adopted_v or 0) if design else required.rho_v,
            rho_v_shear_required=required.rho_v,
            rho_h_min=minimum["rho_h_min"], rho_v_min=minimum["rho_v_min"], minimum_threshold_kg=minimum["umbral"],
            minimum_case=2 if minimum["Vu_mayor"] else 1, factor_capacity=factor if known else None, R=r,
            factor_capacity_unrestricted=unrestricted if known else None,
            Mn_tf_m=moment_nominal, Mua_tf_m=abs(moment) / 100000, Vu_analysis_kg=abs(v),
            Vu_capacity_kg=shear.Vu_cap if known else None, Vc_kg=vc, Vs_adopted_kg=vs, Vn_kg=vn, phi_Vn_kg=C.PHI_SHEAR * vn,
            Vn_max_kg=C.SHEAR_COEF_2 * mat.sqrt_fc * geo.Acw, concrete=shear.details,
            As_h_cm2_per_m=adopted_h * thickness * 100, As_v_cm2_per_m=(adopted_v or 0) * thickness * 100,
            As_h_required_cm2_per_m=required.rho_h * thickness * 100,
            As_v_required_cm2_per_m=(max(required.rho_v, adopted_v or 0) if design else required.rho_v) * thickness * 100,
            envelope_method=bounds.get("method") if bounds else "Demanda simultánea",
            amplification_method="Cota superior R" if bounded_amplification else "Mn/Mua limitado por R" if amplification else "Sin amplificación",
        )
    if not covered:
        results.append(check("Almas efectivas", None, note="Declare las dimensiones de cada dirección resistente para dimensionar el acero."))
    for axis in (2, 3):
        if abs(float(force[f"V{axis}"])) > 1e-9 and axis not in covered:
            results.append(check(f"Corte V{axis}", None, note="Dirección de corte sin alma efectiva definida."))
    return results, details
