"""Cobertura explícita de las verificaciones del flujo original de muros."""

from axis.muros.plate_status import status


def stage_results(story):
    controls = story["checks"] + [item for case in story.get("cases", []) for item in case["checks"]]
    stages = (
        ("Carga axial", ("Dominio axial",)),
        ("Interacción por fibras", ("Interacción PMM",)),
        ("Espesor", ("espesor",)),
        ("Acero horizontal", ("cuantía horizontal", "acero horizontal adoptado", "espaciamiento horizontal", "cortinas horizontales")),
        ("Acero vertical", ("cuantía vertical", "acero vertical CAD", "espaciamiento vertical", "cortinas verticales")),
        ("Cortante", ("corte amplificado", "límite Vn", "Corte V")),
        ("Deslizamiento y juntas", ("junta",)),
        ("Elementos de borde", ("borde", "confinamiento")),
        ("Agrietamiento", ("Agrietamiento",)),
    )
    result = []
    for name, words in stages:
        selected = [item for item in controls if any(word.lower() in item["name"].lower() for word in words)]
        result.append(dict(name=name, state=status(selected) if selected else "SIN VERIFICAR", controls=len(selected),
                           notes=sorted({item["note"] for item in selected if item.get("note")})))
    return result
