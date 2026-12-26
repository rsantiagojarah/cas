"""Presenta resultados persistidos de generación estática; no recalcula fuerzas."""


def render_plan(result):
    plan = result["plan"]
    lines = ["# Patrones estáticos derivados del análisis espectral", "", f"Estado: {result['status']}",
             f"Modelo: {plan['snapshot']['model']['path']}", "", plan["interpretation"], "",
             "Método: Fi = Vi − Vi+1; γ = max(1, Vmín / Vdin,base). Unidades: tf y m.", ""]
    for axis in ("X", "Y"):
        direction = plan["directions"][axis]
        check = direction["minimum"]
        lines.extend([f"## Dirección {axis}", "",
                      f"Casos fuente: {plan['snapshot']['spectra'][axis]} / {plan['snapshot']['statics'][axis]}.",
                      f"Análisis CAS: {plan['analyses'][axis]['id']}.",
                      f"V estático = {check['cortante_estatico']:.4f} tf; V mínimo = {check['cortante_minima_requerida']:.4f} tf.",
                      f"V dinámico capturado = {direction['captured_base_tf']:.4f} tf; "
                      f"V objetivo = {direction['target_base_tf']:.4f} tf; ajuste = {direction['adjustment']:.6f}.", "",
                      "| Piso | Elevación [m] | V espectral [tf] | V objetivo [tf] | F aplicada [tf] |",
                      "|---|---:|---:|---:|---:|"])
        for row in direction["rows"]:
            lines.append(f"| {row['story']} | {row['elevation_m']:.3f} | {row['spectral_shear_tf']:.4f} | "
                         f"{row['target_shear_tf']:.4f} | {row['force_tf']:.4f} |")
        lines.append("")
    lines.extend([f"Patrones/casos lineales: {len(plan['patterns'])}. Combinaciones firmadas: {len(plan['combinations'])}.",
                  "Alcance: patrones horizontales X/Y. La acción vertical permanece en los casos originales.",
                  "Los casos E0 actúan en el centro de masa; EP/EM añaden Mz = r × F con excentricidad explícita.",
                  f"Factor ortogonal adoptado: {plan['orthogonal']:.2f}.",
                  "Las definiciones espectrales y las combinaciones originales se conservan.", "",
                  f"Detalle completo: {result['folder']}\\plan.json"])
    if result.get("application", {}).get("backup"):
        lines.append("Respaldo del modelo: " + result["application"]["backup"])
    return "\n".join(lines) + "\n"
