"""Cálculo por filas ETABS simultáneas; cada control declara su propia envolvente."""

import math
from axis.interaction import InteractionSurface
from axis.muros.coordinates import assignment_transform, transform_demand
from axis.muros.single_story import design_wall
from axis.muros.models import WallGeometry, WallMaterials, WallLoads, Reinforcement
from axis.muros.serialization import _serialize
from axis.muros.joints import verify_joint
from axis.muros.constants import RNE as C
from axis.muros.amplification import critical_height, capacity_factor
from axis.muros.checks import compression_capacity


def evaluate_cases(result, floors, forces, assignment, diagrams, definition):
    material = WallMaterials(float(definition["fc"]), float(definition["fy"]), float(definition["fyt"]))
    lm, thickness = float(definition["lm"]), float(definition["t"])
    mapping = {str(f.get("Story", "")): int(f["piso"]) for f in floors}
    nominal = None
    try:
        transform = assignment_transform(assignment)
        points = diagrams.get(f"{assignment.get('Diagrama_Nominal', '')}_nominal")
        if points:
            nominal = InteractionSurface(points)
    except ValueError:
        transform = {}
    original = {int(p["piso"]): p for p in result["pisos"]}
    critical = critical_height(forces, floors, lm)
    amplification_evaluated = {}
    for floor in floors:
        number = int(floor["piso"])
        cases = [r for r in forces if mapping.get(str(r["Story"])) == number]
        if not cases:
            continue
        before = original[number]
        height = float(floor["hm"])
        geometry = WallGeometry(height, lm, thickness, bool(floor.get("is_basement", False)))
        remaining_height = sum(float(f["hm"]) for f in floors if int(f["piso"]) >= number)
        calculated = []
        start_height = sum(float(f["hm"]) for f in floors if int(f["piso"]) < number) / 100
        active = start_height < critical and number > int(result.get("n_sotanos", 0))
        amplification_evaluated[number] = True
        for force in cases:
            p, v, m2, m3 = (float(force[k]) for k in ("P", "V2", "M2", "M3"))
            factor, mn, evaluated = capacity_factor(force, nominal, transform, float(result.get("R", 6)), active)
            amplification_evaluated[number] &= evaluated
            c_value = floor.get("c")
            c_value = float(c_value) if c_value not in (None, "", "None") else None
            loads = WallLoads(p * 1000, v * 1000, m3 * 100000, c=c_value, Mn_manual=mn * 100000 if mn is not None else None)
            joint_area = result.get("joint_Av")
            design = design_wall(
                result["nombre"],
                geometry,
                material,
                loads,
                boundary_method="ESFUERZO",
                joint_Av=joint_area,
                joint_mu=float(result.get("joint_mu", 1)),
                R=result.get("R"),
                vu_cap_demand=abs(v) * 1000 * factor,
                vu_for_min_steel=abs(v) * 1000,
                hm_for_Vc=remaining_height,
                nu_junta_kg=before.get("Nu_junta_kg", 0),
            )
            calculated.append((_serialize(design), loads, force))
        rh = max(r[0]["rho_h"] for r in calculated)
        rv = max(r[0]["rho_v"] for r in calculated)
        vc = min(r[0]["Vc"] for r in calculated)
        vs = geometry.Acw * rh * material.fyt
        vn = vc + vs
        demand = max(r[0]["Vu_cap"] for r in calculated)
        before.update(
            rho_h=rh,
            rho_v=rv,
            Vc=vc,
            Vs=vs,
            Vn=vn,
            phi_Vn=C.PHI_SHEAR * vn,
            Vu_cap=demand,
            Vu_orig=max(abs(r[1].Vu) for r in calculated),
            corte_ok=C.PHI_SHEAR * vn >= demand * (1 - 1e-9),
            vn_limit_ok=vn <= C.SHEAR_COEF_2 * material.sqrt_fc * geometry.Acw * (1 + 1e-9),
            geometry_ok=all(r[0]["geometry_ok"] for r in calculated),
            borde_evaluado=all(r[0]["borde_evaluado"] for r in calculated),
            corte_capacidad_evaluada=amplification_evaluated[number],
            borde_requiere_piso=any(r[0]["borde_requiere"] for r in calculated),
        )
        joint_results = []
        area = float(result["joint_Av"]) if result.get("joint_Av") is not None else rv * geometry.Acw
        for _, loads, _ in calculated:
            joint_results.append(
                verify_joint(
                    geometry,
                    material,
                    loads,
                    abs(loads.Vu),
                    area,
                    float(result.get("joint_mu", 1)),
                    before.get("Nu_junta_kg", 0),
                )
            )
        before["junta_ok"] = all(j.ok for j in joint_results)
        before["Av_joint"] = area
        before["phi_Vn_joint"] = min(j.phi_Vn_joint for j in joint_results)
        before["envolventes"] = "Vc mínimo; Vu_cap máximo; acero común a todas las combinaciones/extremos."
        # Mantener las filas originales completas: signos, direcciones y procedencia.
        before["combinaciones_evaluadas"] = len(calculated)
        axial_capacity = compression_capacity(geometry, material, float(result.get("k_buckling", 1)))
        centered = [loads for _, loads, _ in calculated if abs(loads.Mu) < 1e-9 and loads.Pu < 0]
        before["phi_Pn_compresion"] = axial_capacity
        before["compresion_ok"] = all(-loads.Pu <= axial_capacity for loads in centered) if centered else None
    return result
