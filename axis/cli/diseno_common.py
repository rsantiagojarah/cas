"""Diseno common: responsabilidad extraída del módulo handlers_diseno."""

from __future__ import annotations


def _nombres_momentos_estructurados(tramos: int, secciones: int, momentos_por_seccion: int) -> list[str]:
    """Genera nombres en orden: tramo -> sección -> momento (neg, pos si hay 2)."""
    nombres = []
    sufijos = ("_neg", "_pos") if momentos_por_seccion == 2 else ("",)
    for t in range(1, tramos + 1):
        for s in range(1, secciones + 1):
            for k in range(momentos_por_seccion):
                suf = sufijos[k] if momentos_por_seccion == 2 else ""
                if tramos == 1 and secciones == 1:
                    nom = ("neg", "pos")[k] if momentos_por_seccion == 2 else "M1"
                elif tramos == 1:
                    nom = f"S{s}{suf}"
                elif secciones == 1:
                    nom = f"T{t}{suf}"
                else:
                    nom = f"T{t}_S{s}{suf}"
                nombres.append(nom)
    return nombres


FLUJO_FLEXION_VIGA = """
Procedimiento de diseño a flexión vigas (E.060, criterio cuantía máxima):
  • d = h - rec; se usa |Mu| (momento en valor absoluto). Mu = 0 → As req. = Asmin.
  • Bloque Whitney: a = d - √(d² - 2·Mu/(φ·0.85·fc·b))   [Art. 10.2.7.1], φ=0.9
  • a_max = 0.75·a_bal (cuantía balanceada)   [Art. 10.3.4]
  • Si a ≤ a_max → VSR: As = Mu/(φ·fy·(d - a/2)), As' = 0   [Art. 10.2]
  • Si a > a_max → VDR: As y As' por equilibrio (acero en compresión)
  • Asmin vigas: max(0.7√fc·b·d/fy, 1.4·b·d/fy)   [Art. 10.5.1]
  • As_colocar = max(As por momento, Asmin). Unidades: Mu Tn-m, fc/fy kg/cm², b/h/rec cm.

"""


FLUJO_FLEXION_LOSA = """
Flujo de diseño (E.060, losa simplemente reforzada, sin As'):
  • d = h - rec
  • Bloque Whitney: a = d - √(d² - 2·Mu/(φ·0.85·fc·b))   [Art. 10.2.7.1], φ=0.9
  • Cuantía balanceada: c_bal = εc·d/(εc + fy/Es), a_bal = β1·c_bal, a_max = 0.75·a_bal   [Art. 10.3.4]
  • Si a > a_max → no se calcula As, se indica * en As req.
  • As por momento: As = Mu/(φ·fy·(d - a/2))   [Art. 10.2]
  • As mínima losa: Asmin = 0.0018·b·d
  • As máxima VSR: Asmax = 0.85·fc·a_max·b/fy   [Art. 10.3.5]
  • As req. = max(As, Asmin). Unidades: Mu en Tn-m, fc/fy kg/cm², b/h/rec cm.

"""


FLUJO_CORTANTE_VIGA = """
Procedimiento de diseño a cortante vigas (E.060):
  • d = h - rec; Vu en Tn. Vc = 0.53·√(fc)·b·d   [Art. 11.3.1], φ = 0.85
  • Si Vu ≤ φ·Vc/2: no se requiere refuerzo por cortante (Av/s = 0)
  • Si φ·Vc/2 < Vu ≤ φ·Vn_max: Vs = Vu/φ - Vc; Av/s = Vs/(fy·d)   [Art. 11.3.1]
  • Si Vu > φ·Vn_max: aumentar peralte o fc (sección insuficiente)
  • Vs_max = 2.1·√(fc)·b·d; Vn_max = Vc + Vs_max. s_max según Art. 11.3.1.

"""


FLUJO_CORTANTE_LOSA = """
Flujo de diseño cortante losa (E.060, sin estribos; todo el cortante lo absorbe el concreto):
  • d = h - rec
  • Vc = 0.53·√(fc)·b·d   [Art. 11.3.1], unidades kg (fc kg/cm², b y d cm)
  • φ = 0.85   [Art. 9.3.2.1]
  • Verificación: Vu ≤ φ·Vc  → Cumple (Sí/No). Si Vu > φ·Vc se debe aumentar peralte o fc.
  • Unidades: Vu en Tn, fc kg/cm², b/h/rec cm.

"""
