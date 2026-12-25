"""Inercia common: responsabilidad extraída del módulo handlers_inercia."""

from __future__ import annotations

FLUJO_IE_PROMEDIO = """
Cálculo Ie ponderado (E.060, deflexiones):
  Por elemento (b, h, d, d', fc): Ig = b*h³/12; Ec = 15000*sqrt(fc); n = Es/Ec (Es=2e6);
  Mcr = fr*Ig/y, fr = 2*sqrt(fc), y = h/2 (Mcr en Tn·m).
  Por sección (As, As', Ma): Icr con sección transformada (duplicando aporte As');
  si Ma <= Mcr -> Ie = Ig; si Ma > Mcr -> Ie = (Mcr/Ma)³*Ig + [1-(Mcr/Ma)³]*Icr.
  Ie promedio: continuo_ambos = (Ie1+Ie2+2*Ie3)/4; continuo_uno = (Ie2+2*Ie3)/3;
  simplemente_apoyado = Ie(centro); voladizo = Ie(apoyo).

"""
