"""Lectura adicional de cortantes, combinaciones y luz libre; no crea ni analiza casos en ETABS."""
from axis.columnas.load_combinations import expand_combination
from axis.columnas.validation import number
from axis.data.column_bd_capture import csi_array
from axis.data.column_property_factors import api_values, frame_length_cm
from axis.data.column_tables import column_forces
from axis.data.plate_forces import LENGTH_M


def case_kind(sap, name):
    result = {}
    try:
        kind = int(api_values(sap.LoadCases.GetTypeOAPI(name), "Tipo de caso")[0])
        result["type"] = kind
        if kind == 4:
            result["seismic"] = True
        elif kind == 1:
            initial = api_values(sap.LoadCases.StaticLinear.GetInitialCase(name), "Condición inicial")[0]
            if str(initial or "").strip().lower() not in ("", "none", "zero"):
                raise ValueError("Caso estático con condición inicial.")
            loads = csi_array(sap.LoadCases.StaticLinear.GetLoads(name), "Cargas estáticas")
            seismic, gravity = False, False
            result["loads"] = []
            for kind, pattern, coefficient in loads:
                if number(coefficient, "Factor") == 0:
                    continue
                load_type = 5 if kind == "Accel" else int(api_values(sap.LoadPatterns.GetLoadType(pattern), "Patrón")[0])
                result["loads"].append(dict(kind=kind, name=pattern, factor=coefficient, pattern_type=load_type))
                seismic |= load_type == 5
                gravity |= load_type != 5
            if seismic and gravity:
                raise ValueError("Caso mixto con componentes sísmicas y no sísmicas; se requieren casos separados.")
            result["seismic"] = seismic
        else:
            raise ValueError("Tipo de caso incompatible con descomposición lineal.")
    except Exception as exc:
        result["error"] = str(exc)
    return result


def capture_shear(sap, combinations, names, reader, force_unit, length_unit):
    result = dict(combinations={}, cases={}, geometry={})

    def combination(name, path=()):
        if name in path or len(path) >= 100:
            raise ValueError("Combinación cíclica o anidamiento excesivo.")
        if name in result["combinations"]:
            return
        definition = result["combinations"][name] = {}
        try:
            definition["type"] = int(api_values(sap.RespCombo.GetTypeCombo(name), "Tipo de combinación")[0])
            members = csi_array(sap.RespCombo.GetCaseList(name), "Casos de combinación")
            definition["members"] = [dict(kind=int(kind), name=child, factor=float(factor)) for kind, child, factor in members]
            for member in definition["members"]:
                if member["factor"] == 0:
                    continue
                if member["kind"] == 1:
                    combination(member["name"], (*path, name))
                elif member["kind"] == 0 and member["name"] not in result["cases"]:
                    result["cases"][member["name"]] = case_kind(sap, member["name"])
            expand_combination(name, result["combinations"])
        except Exception as exc:
            definition["error"] = str(exc)

    for name in combinations:
        combination(name)
    cases = sorted(name for name, value in result["cases"].items() if value.get("type") == 1)
    base = []
    if cases:
        raw, result["selection"] = reader(sap, "Element Forces - Columns", [], cases=cases)
        base = column_forces(raw, force_unit, length_unit)
    scale = LENGTH_M[length_unit] * 100
    for name in names:
        geometry = result["geometry"][name] = {}
        try:
            length = frame_length_cm(sap, name, scale)
            auto, end_i, end_j, rigid = api_values(sap.FrameObj.GetEndLengthOffset(name), "EndLengthOffset", 4)[:4]
            end_i, end_j = number(end_i, "Offset I", nonnegative=True)*scale, number(end_j, "Offset J", nonnegative=True)*scale
            geometry.update(length_cm=length, end_i_cm=end_i, end_j_cm=end_j,
                            clear_height_cm=number(length-end_i-end_j, "Altura libre", positive=True),
                            automatic_offsets=bool(auto), rigid_zone_factor=rigid,
                            source="ETABS: coordenadas y GetEndLengthOffset")
        except Exception as exc:
            geometry["error"] = str(exc)
    return result, base
