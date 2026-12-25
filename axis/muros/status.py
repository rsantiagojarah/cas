"""Distingue una falla demostrada de una comprobación sin información suficiente."""


def story_status(story):
    known = ("geometry_ok", "corte_ok", "vn_limit_ok", "junta_ok", "compresion_ok")
    if any(story.get(key) is False for key in known):
        return "NO CUMPLE"
    if story.get("flexion_evaluada"):
        if story.get("flexion_ok") is False or story.get("cracking_ok") is False:
            return "NO CUMPLE"
    required = (
        "geometry_ok",
        "flexion_evaluada",
        "flexion_ok",
        "corte_ok",
        "vn_limit_ok",
        "cracking_ok",
        "junta_ok",
        "borde_evaluado",
    )
    if any(story.get(key) is not True for key in required):
        return "SIN VERIFICAR"
    if story.get("corte_capacidad_evaluada", True) is not True:
        return "SIN VERIFICAR"
    return "CUMPLE"


def design_status(result):
    states = [story_status(story) for story in result.get("pisos", [])]
    if "NO CUMPLE" in states:
        return "NO CUMPLE"
    boundary = result.get("borde_global_detalle") or {}
    if not states or "SIN VERIFICAR" in states or boundary.get("evaluated", True) is not True:
        return "SIN VERIFICAR"
    return "CUMPLE"
