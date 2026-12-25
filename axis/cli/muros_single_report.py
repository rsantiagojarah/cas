"""Comandos y cálculos extraídos por responsabilidad; contratos públicos conservados."""

from __future__ import annotations
from axis.cli.muros_report import _yes


def _format_design_output(r: dict, Pu_tn: float, Vu_tn: float, Mu_tnm: float) -> str:
    """Formatea la salida del diseño de un muro para el CLI."""
    nombre = r["nombre"]
    ok_global = r.get("diseno_ok", False)
    estado = r.get("estado_diseno", "CUMPLE" if ok_global else "NO CUMPLE")

    # Convertir de vuelta a Tn / Tn-m para mostrar
    Mn_tnm = r["Mn"] / 100000.0
    phi_Mn_tnm = r["phi_Mn"] / 100000.0
    Mua_tnm = r["Mua"] / 100000.0
    Mcr_tnm = r["Mcr"] / 100000.0 if r.get("Mcr") else 0.0

    Vu_cap_tn = r["Vu_cap"] / 1000.0
    Vc_tn = r["Vc"] / 1000.0
    Vs_tn = r["Vs"] / 1000.0
    Vn_tn = r["Vn"] / 1000.0
    phi_Vn_tn = r["phi_Vn"] / 1000.0

    lines = [
        f"{'=' * 60}",
        f"  DISENO DE MURO: {nombre}   ->   {estado}",
        f"{'=' * 60}",
        "",
        "  1. ESPESOR",
        f"     {r['thickness_msg']}",
        "",
        "  2. SOLICITACIONES",
        f"     Pu = {Pu_tn:.2f} Tn   |   Vu = {Vu_tn:.2f} Tn   |   Mu = {Mu_tnm:.2f} Tn-m",
        "",
        "  3. REFUERZO PRELIMINAR",
        f"     rho_h = {r['rho_h']:.4f}   |   rho_v = {r['rho_v']:.4f}",
        "",
        "  4. FLEXION",
        f"     Mn  = {Mn_tnm:.2f} Tn-m   |   phi*Mn = {phi_Mn_tnm:.2f} Tn-m",
        f"     Mua = {Mua_tnm:.2f} Tn-m   ->   {_yes(r['flexion_ok']) if r.get('flexion_evaluada') else 'SIN VERIFICAR'}",
        "",
        "  5. AGRIETAMIENTO",
        f"     Mcr = {Mcr_tnm:.2f} Tn-m",
        f"     phi*Mn >= Mcr   ->   {_yes(r.get('cracking_ok'))}",
        "",
        "  6. CORTE (con amplificacion por capacidad)",
        f"     Vu_cap = {Vu_cap_tn:.2f} Tn   (amplificado min(Mn/Mua,R))",
    ]
    if r.get("R") is not None:
        lines.append(f"     R = {float(r['R']):g}")
    lines += [
        f"     Vc = {Vc_tn:.2f} Tn   |   Vs = {Vs_tn:.2f} Tn   |   Vn = {Vn_tn:.2f} Tn",
        f"     phi*Vn = {phi_Vn_tn:.2f} Tn   ->   {'CUMPLE' if r['corte_ok'] else 'NO CUMPLE'}",
        f"     Vn <= 2.6*sqrt(f'c)*Acw: {'Si' if r['vn_limit_ok'] else 'No'}",
        "",
        "  7. ELEMENTOS DE BORDE",
        f"     Metodo: {r.get('borde_metodo', '-')}",
        f"     Requiere: {('SI' if r.get('borde_requiere') else 'NO') if r.get('borde_evaluado') else 'SIN VERIFICAR'}",
    ]

    bd = r.get("borde_detalle", "")
    if r.get("borde_requiere") and bd:
        lines.append(_format_boundary_detail(r.get("borde_metodo", ""), bd))

    if r.get("junta_ok") is not None:
        lines += [
            "",
            "  8. JUNTAS DE CONSTRUCCION",
            f"     ->   {'CUMPLE' if r['junta_ok'] else 'NO CUMPLE'}",
        ]

    lines += ["", f"{'-' * 60}"]
    return "\n".join(lines)


def _format_boundary_detail(method: str, detail_str: str) -> str:
    """Formatea el detalle de elementos de borde en texto legible."""
    try:
        import ast

        d = ast.literal_eval(detail_str) if isinstance(detail_str, str) else detail_str
    except Exception:
        return f"     Detalle: {detail_str}"

    lines = []
    if method == "DEFORMACION":
        lines.append(f"     c_base = {d.get('c_base', '-')} cm")
        lines.append(
            f"     C_lim  = {d.get('C_lim', '-')} cm   " f"(c_base {'>=  ' if d.get('c_base', 0) >= d.get('C_lim', 0) else '<   '}C_lim)"
        )
        lines.append(f"     du/H   = {d.get('ratio_du_H', '-')}   " f"(>= 0.005: {'Si' if d.get('ratio_min_ok') else 'No'})")
        if d.get("L_ext"):
            lines.append(f"     L_ext  = {d.get('L_ext')} cm")
        if d.get("largo_borde"):
            lines.append(f"     Largo borde = {d.get('largo_borde')} cm")
    elif method == "ESFUERZO":
        lines.append(f"     sigma_max = {d.get('sigma_max', '-')} kg/cm2")
        lines.append(f"     Limite ON  = {d.get('limit_ON', '-')} kg/cm2  (0.20 f'c)")
        lines.append(f"     Limite OFF = {d.get('limit_OFF', '-')} kg/cm2  (0.15 f'c)")
        if d.get("largo_borde"):
            lines.append(f"     Largo borde = {d.get('largo_borde')} cm")
    else:
        lines.append(f"     Detalle: {detail_str}")
    return "\n".join(lines)
