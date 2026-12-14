"""Diseño/verificación de estribos por columna y piso, desde demandas originales y capacidades nominales."""
from collections import defaultdict
from axis.columnas.validation import DesignFailure, key, number, pending
from axis.columnas.shear_config import column_settings, validate_shear_config
from axis.columnas.shear_geometry import shear_geometry
from axis.columnas.shear_demands import design_demand, local_rule, nominal_local_surface
from axis.columnas.shear_strength import required_steel, provided_strength, shear_strength, torsion_screen
from axis.columnas.shear_detailing import adopt_spacing, detailing


def state_of_checks(states):
    return "NO CUMPLE" if "NO CUMPLE" in states else "CUMPLE" if states and set(states) == {"CUMPLE"} else "SIN VERIFICAR"


def compute_column_shear(inputs, *, scope="all"):
    config = validate_shear_config(inputs["shear"])
    if config.get("model") and config["model"] != inputs.get("import", {}).get("model"):
        raise ValueError("El armado transversal pertenece a otro modelo; vuelva a asignarlo.")
    forces, properties, assignments = defaultdict(list), defaultdict(list), defaultdict(list)
    for row in inputs["col_esfuerzos"]:
        forces[key(row)].append(row)
    for prop in inputs["col_props"]:
        properties[key(prop)].append(prop)
    for row in inputs["col_asignaciones"]:
        assignments[str(row.get("Unique_Name", "")).upper()].append(row)
    surfaces, results = {}, []
    configured = {key(dict(Story=row["story"], Unique_Name=row["unique_name"])) for row in config["columns"]}
    for identity in sorted(set(forces) | set(properties) | configured):
        try:
            rows = forces[identity]
            settings = column_settings(config, identity)
            if scope != "all":
                raise ValueError("Cortante requiere todas las estaciones; Station 0 es un alcance parcial.")
            if len(properties[identity]) != 1 or len(assignments[identity[1]]) != 1 or not rows:
                raise ValueError("Faltan propiedades, demandas o asignación única de sección.")
            prop, assignment = properties[identity][0], assignments[identity[1]][0]
            name = assignment.get("Diagrama_Nominal")
            bundle = inputs.get("fibers", {}).get("sections", {}).get(name, {})
            captured = inputs.get("shear_capture", {}).get("geometry", {}).get(identity[1], {})
            geometry = shear_geometry(settings, prop, assignment, bundle, captured)
            try:
                torsion = torsion_screen(rows, geometry, prop["fc"])
            except (ValueError, TypeError) as exc:
                torsion = dict(passes=False, checks=[], rule="11.6.1(c)", reason=str(exc))
            frame = inputs.get("axes", {}).get(identity[1], {})
            rules = {axis: local_rule(config, frame, axis) for axis in (2, 3)}
            detail_rule = "21.6" if any(rule[0] == "21.6" for rule in rules.values()) else (
                "21.4" if any(rule[0] == "21.4" for rule in rules.values()) else "11")
            signature = (name, *(assignment.get(field) for field in ("Giro", "Origen2", "Origen3", "EjesConfirmados")))
            surface = None
            if detail_rule != "11":
                if signature not in surfaces:
                    points = inputs["diagramas"].get(f"{name}_nominal", [])
                    if not points:
                        raise ValueError("Falta la superficie nominal para el cortante por capacidad.")
                    surfaces[signature] = nominal_local_surface(points, assignment)
                surface = surfaces[signature]
            directions, demands, vc_sources = {}, {}, {}
            for axis in (2, 3):
                demand = design_demand(rows, axis, rules[axis][0], geometry, surface,
                                       inputs.get("shear_capture", {}), inputs.get("col_casos_cortante", []))
                strengths = [(row, shear_strength(prop["fc"], settings["fyt"], geometry["Ag"], geometry[f"h{5-axis}"],
                              geometry[f"d{axis}"], row.get("P"), zero_concrete=settings.get("zero_concrete") is True)) for row in rows]
                source, strength = min(strengths, key=lambda item: item[1]["Vc"])
                required = required_steel(demand["Vu_Design"], strength, geometry[f"d{axis}"])
                detail = detailing(geometry, settings, detail_rule, axis, strength, required)
                directions[axis] = strength, required, detail
                demands[axis], vc_sources[axis] = demand, source
            insufficient = [axis for axis, (_, required, _) in directions.items() if not required["Section_Passes"]]
            if insufficient:
                for axis in (2, 3):
                    failed = axis in insufficient
                    results.append(dict(Story=identity[0], Unique_Name=identity[1], Axis=axis, Zone="", Ratio=None,
                                        Estado="NO CUMPLE" if failed else "SIN VERIFICAR",
                                        Motivo="Vu excede φ(Vc+Vs máximo)." if failed else "Armado común no definido por insuficiencia de sección.",
                                        **directions[axis][0], **directions[axis][1], **demands[axis]))
                continue
            area, selected = adopt_spacing(settings, directions)
            lo = max(detail[2]["Lo_Required"] for detail in directions.values())
            adopted_lo = lo if settings["mode"] == "design" else settings["lo_cm"]
            column_rows = []
            for axis, (strength, required, detail) in directions.items():
                for zone in ("End", "Mid"):
                    if zone == "Mid" and 2*adopted_lo >= geometry["clear_height_cm"]:
                        continue
                    spacing, av = selected[zone], area*settings[f"legs{axis}"]
                    provided = provided_strength(av, spacing, geometry[f"d{axis}"], strength)
                    spacing_limit = detail[f"S_{zone}_Limit"]
                    av_required = max(required["Av_s_Required"], detail["Ash_s_Required"] if zone == "End" else 0)
                    checks = dict(Resistencia=provided["Phi_Vn"] >= demands[axis]["Vu_Design"]*(1-1e-10),
                                  Seccion=required["Section_Passes"], Separacion=spacing <= spacing_limit+1e-9,
                                  Acero=av/spacing >= av_required-1e-10, Diametro=detail["Diameter_Passes"],
                                  Ramas=detail["Hx_Passes"], Longitud=adopted_lo >= lo-1e-9)
                    failed = [name for name, passed in checks.items() if not passed]
                    source = vc_sources[axis]
                    state = "NO CUMPLE" if failed else "CUMPLE" if torsion["passes"] else "SIN VERIFICAR"
                    reason = "; ".join(failed)
                    if not torsion["passes"]:
                        reason += ("; " if reason else "") + torsion.get("reason", "Torsión significativa: requiere diseño conjunto V–T.")
                    record = dict(Story=identity[0], Unique_Name=identity[1], Axis=axis, Zone=zone, Mode=settings["mode"],
                                  System=rules[axis][1], Global_Directions=rules[axis][2], Detail_Rule=detail_rule,
                                  Section=name, Diameter_mm=settings["diameter_mm"], Legs=settings[f"legs{axis}"], Av=av,
                                  Spacing_cm=spacing, Av_s_Adopted=av/spacing, Av_s_Final=av_required,
                                  Lo_cm=adopted_lo, Pu_Vc=source["P"], Vc_Case=source.get("Output_Case"),
                                  Vc_Station=source.get("Station"), Ratio=demands[axis]["Vu_Design"]/provided["Phi_Vn"],
                                  Geometry=geometry, Checks=checks, Torsion=torsion, Estado=state,
                                  S_Applicable_Limit=spacing_limit, Motivo=reason,
                                  **strength, **required, **detail, **provided, **demands[axis])
                    column_rows.append(record)
            results.extend(column_rows)
        except DesignFailure as exc:
            results.extend(dict(Story=identity[0], Unique_Name=identity[1], Axis=axis, Zone="", Ratio=None,
                                Estado="NO CUMPLE", Motivo=str(exc)) for axis in (2, 3))
        except (ValueError, TypeError, KeyError, IndexError) as exc:
            results.extend(dict(Story=identity[0], Unique_Name=identity[1], Axis=axis, Zone="", Ratio=None, **pending(exc))
                           for axis in (2, 3))
    return results, shear_summary(results)


def shear_summary(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[key(row)].append(row)
    results = []
    for identity, records in groups.items():
        states = [row["Estado"] for row in records]
        ratios = [row for row in records if row.get("Ratio") is not None]
        worst = max(ratios, key=lambda row: row["Ratio"], default={})
        results.append(dict(Story=identity[0], Unique_Name=identity[1], Ratio_Max=worst.get("Ratio"),
                            Axis=worst.get("Axis"), Zone=worst.get("Zone"), Estado=state_of_checks(states),
                            Motivo="; ".join(dict.fromkeys(row["Motivo"] for row in records if row.get("Motivo")))))
    return results


def combined_summary(pm, shear):
    bending, transverse = {key(row): row for row in pm}, {key(row): row for row in shear}
    result = []
    for identity in sorted(set(bending) | set(transverse)):
        flexure, cut = bending.get(identity, {}), transverse.get(identity, {})
        state = state_of_checks([flexure.get("Estado", "SIN VERIFICAR"), cut.get("Estado", "SIN VERIFICAR")])
        result.append(dict(Story=identity[0], Unique_Name=identity[1], Flexocompresion=flexure.get("Estado", "SIN VERIFICAR"),
                           Cortante=cut.get("Estado", "SIN VERIFICAR"), Ratio_PM=flexure.get("Ratio_Max"),
                           Ratio_V=cut.get("Ratio_Max"), Estado=state,
                           Motivo="; ".join(row["Motivo"] for row in (flexure, cut) if row.get("Motivo"))))
    return result
