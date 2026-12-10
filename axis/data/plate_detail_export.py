"""Anexos del desarrollo de diseño; exporta los cálculos guardados sin repetirlos."""


def detail_records(data):
    result = {name: [] for name in ("cortante", "acero_distribuido", "juntas", "carga_axial", "bordes", "agrietamiento")}
    for wall in data.get("walls", []):
        for story in wall["stories"]:
            for index, case in enumerate(story.get("cases", []), 1):
                raw = case["raw_force"]
                identity = dict(Pier=wall["pier"], Story=story["name"], case_id=index, section=story["section"],
                                combination=raw["Output Case"], location=raw["Location"], step=raw.get("Step Type"))
                for key, name in (("axial", "carga_axial"), ("boundary", "bordes"), ("cracking", "agrietamiento")):
                    detail = case.get(key, {})
                    result[name].append({**identity, **{k: v for k, v in detail.items() if not isinstance(v, (dict, list))}})
                for web in case.get("webs", []):
                    record = {**identity, **{key: value for key, value in web.items() if not isinstance(value, (dict, list))}}
                    record.update({"Vc_" + key: value for key, value in web.get("concrete", {}).items()})
                    result["cortante"].append(record)
                    result["acero_distribuido"].append({k: v for k, v in record.items()
                                                        if k in identity or k.startswith(("rho_", "As_")) or k in ("axis", "reinforcement_mode")})
                    if web.get("joint"):
                        result["juntas"].append({**identity, "axis": web["axis"], **web["joint"]})
    return result
