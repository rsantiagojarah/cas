"""Salida de terminal del cortante persistido, independiente de los generadores Word."""
from axis.presentation.tables import format_table


def render_shear_text(data):
    tables = data["tables"]
    if not tables.get("cortante"):
        return "Sin diseño transversal guardado; configure columna cortante iniciar cortante.json."
    parts = ["DISEÑO POR CORTANTE DE COLUMNAS — RNE E.060", f"Resultado conjunto: {data['state']}"]
    layouts = [
        ("cortante", ("Story", "Unique_Name", "Axis", "Zone", "Vu_Design", "Vc", "Vs_Credited", "Phi_Vn",
                      "Diameter_mm", "Legs", "Spacing_cm", "Ratio", "Estado", "Motivo")),
        ("resumen_diseno", ("Story", "Unique_Name", "Flexocompresion", "Cortante", "Estado")),
    ]
    for stage, columns in layouts:
        parts.extend([stage.upper(), format_table(tables.get(stage, []), columns=columns)])
    return "\n\n".join(parts)
