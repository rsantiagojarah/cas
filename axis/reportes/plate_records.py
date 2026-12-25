"""Selección de resultados guardados para presentar informes de placas."""


def cases(wall, *, descending=False, include_references=False):
    stories = list(reversed(wall["stories"])) if descending else wall["stories"]
    return [(story, index, case) for story in stories for index, case in enumerate(story.get("cases", []), 1)
            if include_references or not case.get("reference_only")]


def web_cases(wall, *, descending=False):
    return [(s, i, c, w) for s, i, c in cases(wall, descending=descending) for w in c.get("webs", [])]


def governing_webs(wall, field, location=None):
    selected = {}
    for story, index, case, web in web_cases(wall):
        if location and case["raw_force"]["Location"] != location:
            continue
        key = (story["name"], web["axis"])
        if key not in selected or (web.get(field) or 0) > (selected[key][3].get(field) or 0):
            selected[key] = (story, index, case, web)
    return list(selected.values())


def governing_cases(wall, field, key, *, minimum=False):
    selected = {}
    for story, index, case in cases(wall):
        old = selected.get(story["name"])
        value = case.get(field, {}).get(key)
        previous = old[2].get(field, {}).get(key) if old else None
        better = value is not None and (previous is None or (value < previous if minimum else value > previous))
        if old is None or better:
            selected[story["name"]] = (story, index, case)
    return list(selected.values())


def control(case, name):
    return next((item["state"] for item in case.get("checks", []) if item["name"] == name), "SIN VERIFICAR")


def stage_control(story, name):
    return next((item["state"] for item in story.get("workflow", []) if item["name"] == name), "SIN VERIFICAR")


def mark(value):
    return {"CUMPLE": "OK", "NO CUMPLE": "NO", "NO REQUIERE": "NR"}.get(value, "SV")


def rounded(value, digits=2):
    return round(float(value), digits) if value is not None else "-"


def tf(value):
    return value / 1000 if value is not None else None


def metres(value):
    return value / 100 if value is not None else None


def floor_number(wall, story):
    return next(i for i, row in enumerate(wall["stories"], 1) if row["name"] == story["name"])
