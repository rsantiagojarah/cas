"""Indicadores geometricos por corte horizontal. No estiman fuerzas ni asignan Ia."""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite, fsum


@dataclass(frozen=True)
class ElementoVertical:
    nombre: str
    tipo: str
    material: str
    seccion: str
    eje: str
    inferior: float
    superior: float
    area: float


def comparar_areas(elementos: list[ElementoVertical], sentido: str):
    if sentido not in ("X", "Y"):
        raise ValueError("Sentido invalido.")
    for e in elementos:
        if not all(map(isfinite, (e.inferior, e.superior, e.area))) or e.inferior >= e.superior or e.area <= 0:
            raise ValueError(f"Geometria invalida en {e.nombre}.")
        if not e.material or e.eje not in ("X", "Y", "XY"):
            raise ValueError(f"Material o eje invalido en {e.nombre}.")
    cotas = sorted({z for e in elementos for z in (e.inferior, e.superior)})
    if len(cotas) < 3:
        raise ValueError("Se requieren al menos dos tramos verticales.")
    grupos = sorted({(e.tipo, e.material) for e in elementos if sentido in e.eje})
    if not grupos:
        raise ValueError("Sin elementos identificados en la direccion solicitada.")
    avisos = set()
    filas = []
    if len({e.material for e in elementos}) > 1:
        avisos.add("Materiales distintos. Revisar cada familia por separado.")
    alturas = {round(e.superior - e.inferior, 5) for e in elementos}
    if len(alturas) > 1:
        avisos.add("Alturas distintas o elementos subdivididos. Verificar luces libres y restricciones.")
    if any(any(e.inferior < z < e.superior for z in cotas) for e in elementos):
        avisos.add("Elementos cruzan cotas intermedias. Los cortes no equivalen necesariamente a pisos.")
    for tipo, material in grupos:
        familia = [e for e in elementos if (e.tipo, e.material) == (tipo, material) and sentido in e.eje]
        tramos = [[e for e in familia if e.inferior <= z < e.superior] for z in cotas[:-1]]
        for i, (actual, arriba) in enumerate(zip(tramos, tramos[1:])):
            if not actual and not arriba:
                continue
            a, b = (round(fsum(e.area for e in grupo), 10) for grupo in (actual, arriba))
            if sorted(e.seccion for e in actual) != sorted(e.seccion for e in arriba):
                avisos.add("Cambia la composicion de secciones o el sistema. Revisar continuidad y transferencia.")
            relacion = a / b if b else None
            if not b:
                estado = "Sin grupo superior"
            elif relacion < 0.65:
                estado = "Posible extrema"
            elif relacion < 0.80:
                estado = "Posible piso debil"
            else:
                estado = "Sin indicio por area"
            filas.append(dict(tipo=tipo, material=material, z0=cotas[i], z1=cotas[i+1], z2=cotas[i+2],
                              cantidad=len(actual), cantidad_sup=len(arriba), area=a, area_sup=b, ratio=relacion, estado=estado))
    return filas, sorted(avisos)
