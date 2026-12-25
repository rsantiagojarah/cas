"""Captura propiedades de columnas en kgf/cm², cm², cm⁴ y cm; solo lectura de la misma sesión."""
from axis.columnas.validation import number, property_state
from axis.data.column_property_factors import api_values, factors_for_column, frame_length_cm, read_design_factors
from axis.data.plate_forces import FORCE_TF, LENGTH_M


def capture_properties(sap, forces, force_unit, length_unit):
    length = LENGTH_M[length_unit] * 100
    stress = FORCE_TF[force_unit] * 1000 / length ** 2
    factors = read_design_factors(sap)
    rows, provenance, sections, concretes, rebars = [], {}, {}, {}, {}
    targets = sorted({(row["Story"], row["Unique_Name"]) for row in forces})
    for story, name in targets:
        row = dict(Story=story, Unique_Name=name, k=None, lu=None, k2=None, k3=None, lu2=None, lu3=None,
                   Ix=None, Iy=None, Ag=None, Ec=None, Bd=None, fc=None, fy=None, h2=None, h3=None)
        source = {"issues": [], "section": None, "concrete": None, "rebar": None,
                  "units": {"force": force_unit, "length": length_unit}, "normalized_units": "kgf, cm"}
        try:
            section, auto = api_values(sap.FrameObj.GetSection(name), "FrameObj.GetSection", 2)[:2]
            source.update(section=section, auto_select=auto)
            if section not in sections:
                shape = int(api_values(sap.PropFrame.GetTypeOAPI(section), "PropFrame.GetTypeOAPI")[0])
                if shape in (12, 14):
                    raise ValueError("Sección automática/no prismática: no hay propiedades únicas para toda la columna.")
                geometry = api_values(sap.PropFrame.GetSectProps(section), "PropFrame.GetSectProps", 6)
                material = api_values(sap.PropFrame.GetMaterial(section), "PropFrame.GetMaterial")[0]
                depths = {}
                if shape == 8:
                    try:
                        rectangle = api_values(sap.PropFrame.GetRectangle(section), "PropFrame.GetRectangle", 4)
                        depths = dict(h2=number(rectangle[2], "t3", positive=True) * length,
                                      h3=number(rectangle[3], "t2", positive=True) * length,
                                      Depth_Source="ETABS GetRectangle: t3=local 2; t2=local 3")
                    except Exception as exc:
                        depths = {"depth_issue": str(exc)}
                sections[section] = (geometry, material, depths)
            geometry, material, depths = sections[section]
            if "depth_issue" in depths:
                source["issues"].append("Dimensiones para momento mínimo: " + depths["depth_issue"])
            else:
                row.update(depths)
            row.update(Ag=number(geometry[0], "Ag", positive=True) * length ** 2,
                       Ix=number(geometry[4], "I22", positive=True) * length ** 4,
                       Iy=number(geometry[5], "I33", positive=True) * length ** 4)
            overwrite = api_values(sap.FrameObj.GetMaterialOverwrite(name), "FrameObj.GetMaterialOverwrite")[0]
            if overwrite and str(overwrite).casefold() not in ("default", "none"):
                material = overwrite
            source["concrete"] = material
            if material not in concretes:
                kind = api_values(sap.PropMaterial.GetTypeOAPI(material), "PropMaterial.GetTypeOAPI")[0]
                if int(kind) != 2:
                    raise ValueError("El material efectivo no es concreto.")
                fc = api_values(sap.PropMaterial.GetOConcrete_1(material), "PropMaterial.GetOConcrete_1")[0]
                ec = api_values(sap.PropMaterial.GetMPIsotropic(material), "PropMaterial.GetMPIsotropic")[0]
                concretes[material] = (number(fc, "fc", positive=True) * stress, number(ec, "Ec", positive=True) * stress)
            row["fc"], row["Ec"] = concretes[material]
            try:
                rebar = api_values(sap.PropFrame.GetRebarColumn(section), "PropFrame.GetRebarColumn")[0]
                source["rebar"] = rebar
                if rebar not in rebars:
                    kind = api_values(sap.PropMaterial.GetTypeOAPI(rebar), "PropMaterial.GetTypeOAPI")[0]
                    if int(kind) != 6:
                        raise ValueError("El material longitudinal no es de tipo Rebar.")
                    fy = api_values(sap.PropMaterial.GetORebar_1(rebar), "PropMaterial.GetORebar_1")[0]
                    rebars[rebar] = number(fy, "fy", positive=True) * stress
                row["fy"] = rebars[rebar]
            except Exception as exc:
                source["issues"].append(f"Acero longitudinal: {exc}")
        except Exception as exc:
            source["issues"].append(str(exc))
        try:
            try:
                object_length = frame_length_cm(sap, name, length)
            except Exception as exc:
                object_length = None
                source["issues"].append(str(exc))
            values, source["factors"] = factors_for_column(factors, name, story, object_length)
            row.update(values)
            source["issues"].extend(source["factors"]["issues"])
        except Exception as exc:
            source["issues"].append(str(exc))
        rows.append(property_state(row))
        provenance.setdefault(story, {})[name] = source
    return rows, provenance
