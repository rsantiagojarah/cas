"""Site data 2026: responsabilidad extraída del módulo tables_e030_2026."""

from __future__ import annotations
from typing import Optional

FACTOR_ZONA: dict[int, float] = {
    4: 0.45,
    3: 0.35,
    2: 0.25,
    1: 0.10,
}


FACTOR_SUELO_S: dict[int, dict[str, Optional[float]]] = {
    4: {"s0": 0.80, "s1": 1.00, "s2": 1.10, "s3": 1.20, "s4": None},
    3: {"s0": 0.80, "s1": 1.00, "s2": 1.15, "s3": 1.20, "s4": 1.30},
    2: {"s0": 0.80, "s1": 1.00, "s2": 1.30, "s3": 1.40, "s4": 1.70},
    1: {"s0": 0.80, "s1": 1.00, "s2": 1.30, "s3": 1.60, "s4": 2.40},
}


PERIODOS_TP_TL: dict[str, dict[str, Optional[float]]] = {
    "s0": {"tp": 0.30, "tl": 3.0},
    "s1": {"tp": 0.40, "tl": 2.5},
    "s2": {"tp": None, "tl": None},
    "s3": {"tp": None, "tl": None},
    "s4": {"tp": 1.20, "tl": 1.6},
    "s5": {"tp": None, "tl": None},
}


FACTOR_USO: dict[str, float] = {
    "A": 1.50,
    "B": 1.30,
    "C": 1.00,
}


FACTOR_R0: dict[str, float] = {
    "acero_smf": 8.0,
    "acero_imf": 5.0,
    "acero_omf": 4.0,
    "acero_scbf": 7.0,
    "acero_ocbf": 4.0,
    "acero_ebf": 8.0,
    "portico_concreto": 8.0,
    "dual": 7.0,
    "muros_estructurales": 6.0,
    "emdl": 3.5,
    "albanileria_confinada": 3.0,
    "madera": 7.0,
}


TABLA_ZONA = [
    {"Zona Sismica": "Zona 4", "Factor de Zona (Z)": 0.45},
    {"Zona Sismica": "Zona 3", "Factor de Zona (Z)": 0.35},
    {"Zona Sismica": "Zona 2", "Factor de Zona (Z)": 0.25},
    {"Zona Sismica": "Zona 1", "Factor de Zona (Z)": 0.10},
]


TABLA_PERFIL_DESC = [
    {"Perfil": "S0", "Descripcion": "Roca", "Vs (m/s)": ">= 800", "N60": "-", "Su (kPa)": "-"},
    {"Perfil": "S1", "Descripcion": "Suelos muy rigidos", "Vs (m/s)": "550 a <800", "N60": "> 50", "Su (kPa)": "-"},
    {"Perfil": "S2", "Descripcion": "Suelos rigidos", "Vs (m/s)": "350 a <550", "N60": "30 a 50", "Su (kPa)": "> 100"},
    {"Perfil": "S3", "Descripcion": "Suelos intermedios", "Vs (m/s)": "200 a <350", "N60": "15 a 30", "Su (kPa)": "50 a 100"},
    {"Perfil": "S4", "Descripcion": "Suelos blandos", "Vs (m/s)": "< 200", "N60": "< 15", "Su (kPa)": "< 50"},
    {"Perfil": "S5", "Descripcion": "Suelos excepcionales", "Vs (m/s)": "Especial", "N60": "Especial", "Su (kPa)": "Especial"},
]


TABLA_FACTOR_SUELO_S = [
    {"Zona / Suelo": "Z4", "S0": 0.80, "S1": 1.00, "S2": "1.00-1.10*", "S3": "1.10-1.20*", "S4": "Resp. sitio"},
    {"Zona / Suelo": "Z3", "S0": 0.80, "S1": 1.00, "S2": "1.00-1.15*", "S3": "1.15-1.20*", "S4": 1.30},
    {"Zona / Suelo": "Z2", "S0": 0.80, "S1": 1.00, "S2": "1.00-1.30*", "S3": "1.30-1.40*", "S4": 1.70},
    {"Zona / Suelo": "Z1", "S0": 0.80, "S1": 1.00, "S2": "1.00-1.30*", "S3": "1.30-1.60*", "S4": 2.40},
]


TABLA_PERIODOS_TP_TL = [
    {"Perfil de suelo": "S0", "Tp (s)": 0.30, "Tl (s)": 3.0},
    {"Perfil de suelo": "S1", "Tp (s)": 0.40, "Tl (s)": 2.5},
    {"Perfil de suelo": "S2", "Tp (s)": "0.40-0.60*", "Tl (s)": "2.5-2.0*"},
    {"Perfil de suelo": "S3", "Tp (s)": "0.60-0.90*", "Tl (s)": "2.0-1.6*"},
    {"Perfil de suelo": "S4", "Tp (s)": 1.20, "Tl (s)": 1.6},
    {"Perfil de suelo": "S5", "Tp (s)": "Especial", "Tl (s)": "Especial"},
]


TABLA_PERFIL_STPTL = [
    {"Perfil": "S0", "Factor de Suelo (S)": "por zona", "Tp (s)": 0.30, "Tl (s)": 3.0},
    {"Perfil": "S1", "Factor de Suelo (S)": "por zona", "Tp (s)": 0.40, "Tl (s)": 2.5},
    {"Perfil": "S2", "Factor de Suelo (S)": "intervalo por zona*", "Tp (s)": "0.40-0.60*", "Tl (s)": "2.5-2.0*"},
    {"Perfil": "S3", "Factor de Suelo (S)": "intervalo por zona*", "Tp (s)": "0.60-0.90*", "Tl (s)": "2.0-1.6*"},
    {"Perfil": "S4", "Factor de Suelo (S)": "por zona / estudio", "Tp (s)": 1.20, "Tl (s)": 1.6},
    {"Perfil": "S5", "Factor de Suelo (S)": "Estudio especial", "Tp (s)": "-", "Tl (s)": "-"},
]


TABLA_CATEGORIA = [
    {"Categoria": "A", "Tipo de Edificacion": "Edificaciones esenciales", "U": 1.50},
    {"Categoria": "B", "Tipo de Edificacion": "Edificaciones importantes", "U": 1.30},
    {"Categoria": "C", "Tipo de Edificacion": "Edificaciones comunes", "U": 1.00},
    {"Categoria": "D", "Tipo de Edificacion": "Edificaciones temporales", "U": "Pendiente"},
]


TABLA_SISTEMA = [
    {"Sistema Estructural": "Acero SMF", "R0": 8},
    {"Sistema Estructural": "Acero IMF", "R0": 5},
    {"Sistema Estructural": "Acero OMF", "R0": 4},
    {"Sistema Estructural": "Acero SCBF", "R0": 7},
    {"Sistema Estructural": "Acero OCBF", "R0": 4},
    {"Sistema Estructural": "Acero EBF", "R0": 8},
    {"Sistema Estructural": "Porticos de Concreto Armado", "R0": 8},
    {"Sistema Estructural": "Sistema Dual", "R0": 7},
    {"Sistema Estructural": "Muros Estructurales", "R0": 6},
    {"Sistema Estructural": "Muros de Ductilidad Limitada", "R0": 3.5},
    {"Sistema Estructural": "Albanileria armada o confinada", "R0": 3},
    {"Sistema Estructural": "Madera", "R0": 7},
]


TABLA_CLASIFICACION = [
    {"Sistema": "Portico", "% Cortante Muros": "<= 20%", "% Cortante Porticos": ">= 80%"},
    {"Sistema": "Dual", "% Cortante Muros": "> 20% y < 70%", "% Cortante Porticos": "Complementario"},
    {"Sistema": "Muros estructurales", "% Cortante Muros": ">= 70%", "% Cortante Porticos": "<= 30%"},
]


TABLA_MATERIAL_DISTORSION = [
    {"Material": "Concreto Armado", "Distorsion Max (d/h)": 0.007},
    {"Material": "Acero", "Distorsion Max (d/h)": 0.010},
    {"Material": "Albanileria", "Distorsion Max (d/h)": 0.005},
    {"Material": "Madera", "Distorsion Max (d/h)": 0.010},
    {"Material": "Concreto Armado con Muros de Ductilidad Limitada", "Distorsion Max (d/h)": 0.004},
]


DISTORSION_MAXIMA: dict[str, float] = {
    "concreto_armado": 0.007,
    "acero": 0.010,
    "albanileria": 0.005,
    "madera": 0.010,
    "concreto_ductilidad_limitada": 0.004,
    "emdl": 0.004,
}
