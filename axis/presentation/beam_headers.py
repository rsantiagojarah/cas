"""Beam headers: responsabilidad extraída del módulo tables."""

from __future__ import annotations

VIGAS_HEADER_MAP = {
    "N": "Nº",
    "nombre": "Nombre",
    "fc": "fc\n(kg/cm²)",
    "Vu": "Vu\n(Tn)",
    "fy": "fy\n(kg/cm²)",
    "b": "b\n(cm)",
    "h": "h\n(cm)",
    "rec": "rec\n(cm)",
    "Mu": "Mu\n(Tn-m)",
}


CORTANTE_HEADER_MAP = {
    "N": "Nº",
    "nombre": "Nombre",
    "Vu": "Vu\n(Tn)",
    "d": "d\n(cm)",
    "Vc": "Vc\n(Tn)",
    "As/s req.": "As/s req.\n(cm²/cm)",
    "Error": "Error",
    "phi_Vc_2": "φ·Vc/2\n(Tn)",
    "Vs_max": "Vs_max\n(Tn)",
    "phi_Vn_max": "φ·Vn_max\n(Tn)",
    "Vs": "Vs\n(Tn)",
    "cumple_Vs_max": "cumple\nVs_max",
    "Av_s": "Av/s\n(cm²/cm)",
    "s_max": "s_max\n(cm)",
    "Av_s_min": "Av/s_min\n(cm²/cm)",
}


FLEXION_HEADER_MAP = {
    "N": "Nº",
    "nombre": "Nombre",
    "Mu": "Mu\n(Tn-m)",
    "As": "As\n(cm²)",
    "As'": "As'\n(cm²)",
    "Asmin": "Asmin\n(cm²)",
    "Asmax": "Asmax\n(cm²)",
    "As_colocar": "As col.\n(cm²)",
    "As_prima_colocar": "As' col.\n(cm²)",
}
