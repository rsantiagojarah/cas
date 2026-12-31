"""Salida auditable de la clasificacion y la compatibilidad de R0."""

from axis.presentation.colors import heading
from axis.presentation.tables import format_table


def paso15_sistema(clasificacion, sentido, verificacion=None):
    eje = sentido.lower()
    datos = (clasificacion or {}).get("direcciones", {}).get(eje, {})
    salida = heading(f"15 - Revision del sistema estructural (sentido {sentido})\n")
    salida += f"Caso: {datos.get('caso', 'sin verificar')} | Referencia de corte: {datos.get('story', 'sin verificar')}\n"
    if clasificacion and clasificacion.get("nivel_base"):
        salida += f"Base sismica: {clasificacion['nivel_base']} | Cota: {clasificacion['cota']:g} m\n"
    if "pct_columnas" in datos:
        filas = [
            {"Elemento": nombre, "Cortante (tonf)": round(datos[clave], 4), "% del basal": pct}
            for nombre, clave, pct in (
                ("Basal", "basal", "100"),
                ("Columnas", "columnas", f"{datos['pct_columnas']:.2f}"),
                ("Muros", "muros", f"{datos['pct_muros']:.2f}"),
            )
        ]
        salida += format_table(filas) + "\n"
        if "pct_plano" in datos:
            salida += f"Muros en el plano: {datos['muros_plano']:.4f} tonf ({datos['pct_plano']:.2f} % del basal)\n"
            salida += f"Muros transversales: {datos['transversal']:.2f} % del basal (solo equilibrio)\n"
        salida += f"Error de equilibrio: {datos['error_equilibrio']:.6g} tonf\n"
    salida += f"Estado: {datos.get('estado', 'pendiente')}\n"
    if datos.get("sistema"):
        salida += f"Sistema clasificado: {datos['sistema']}\n"
    motivos = datos.get("motivos", ["No hay datos suficientes para clasificar."])
    salida += "\n".join(f"- {m}" for m in motivos)
    if verificacion:
        salida += f"\nCompatibilidad R0/material: {verificacion['estado']} (R0 usado: {verificacion['r0_usado']:g})\n"
        salida += "\n".join(f"- {m}" for m in verificacion["motivos"])
    salida += "\nEl reparto no verifica el detallado ductil ni las restricciones por categoria y zona."
    return salida
