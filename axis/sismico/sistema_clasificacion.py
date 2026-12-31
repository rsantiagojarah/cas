"""Clasificacion y compatibilidad de R0 con equilibrio verificable."""
from __future__ import annotations

import math


def clasificar_porcentaje(pct_muros):
    if not math.isfinite(pct_muros) or not 0 <= pct_muros <= 100:
        raise ValueError("Porcentaje de muros fuera de rango.")
    if pct_muros <= 20:
        return "portico"
    return "dual" if pct_muros < 70 else "muros_estructurales"


def evaluar_reparto(aportes, basal, eje, tolerancia_relativa=0.005, tolerancia_absoluta=0.001):
    """Tolerancias numericas de auditoria, no limites normativos E.030."""
    if not math.isfinite(basal) or abs(basal) <= tolerancia_absoluta:
        raise ValueError("Cortante basal nulo, insuficiente o no finito.")
    grupos = {}
    columnas = muros = 0.0
    for aporte in aportes:
        fuerza = float(aporte["f" + eje])
        if not math.isfinite(fuerza):
            raise ValueError("Aporte no finito.")
        if aporte["tipo"] == "columna":
            columnas += fuerza
        else:
            muros += fuerza
        grupos[aporte["material"]] = grupos.get(aporte["material"], 0.0) + fuerza
    error = columnas + muros - basal
    tolerancia = max(tolerancia_absoluta, abs(basal) * tolerancia_relativa)
    if abs(error) > tolerancia:
        raise ValueError(f"No cierra equilibrio: error {error:.6g} tonf; tolerancia {tolerancia:.6g} tonf.")
    pcol, pmur = columnas / basal * 100, muros / basal * 100
    if not 0 <= pcol <= 100 or not 0 <= pmur <= 100:
        raise ValueError("Participaciones fuera de rango; revisar signos, elementos y corte.")
    resultado = {"estado": "verificado", "motivos": [], "sistema": None, "r0_max": None,
                 "basal": abs(basal), "columnas": abs(columnas), "muros": abs(muros),
                 "pct_columnas": pcol, "pct_muros": pmur, "error_equilibrio": error,
                 "tolerancia_equilibrio": tolerancia, "aportes": aportes, "grupos": grupos}
    # Conservar la componente transversal en el equilibrio, pero no atribuirla al sistema en el plano.
    planos = [a for a in aportes if a["tipo"] == "muro" and a.get("eje") in (None, eje)]
    en_plano = sum(a["f" + eje] for a in planos)
    porcentaje = 100 * en_plano / basal
    resultado.update(muros_plano=abs(en_plano), pct_plano=porcentaje, transversal=(muros - en_plano) / basal * 100)
    alb = sum(a["f" + eje] for a in planos if a["material"] == "albanileria")
    desconocidos = sum(abs(a["f" + eje]) for a in aportes if a["material"] == "desconocido")
    if desconocidos > tolerancia_absoluta:
        resultado.update(estado="pendiente", motivos=["Hay elementos resistentes con material no identificado; declare su familia."])
    elif abs(grupos.get("acero", 0)) > tolerancia_absoluta:
        resultado.update(estado="pendiente", motivos=["El subtipo sismorresistente del acero requiere verificacion especifica."])
    elif not 0 <= porcentaje <= 100:
        resultado.update(estado="pendiente", motivos=["Aporte en el plano fuera de rango."])
    elif clasificar_porcentaje(porcentaje) != clasificar_porcentaje(pmur):
        resultado.update(estado="pendiente", motivos=["Los aportes transversales cambian la clasificacion. Revisar el sistema."])
    elif abs(alb) > tolerancia_absoluta:
        concreto_muros = sum(a["f" + eje] for a in planos if a["material"] == "concreto_armado")
        if abs(concreto_muros) > tolerancia_absoluta:
            resultado.update(estado="pendiente", motivos=["Coexisten muros de concreto y albanileria en esta direccion; revisar sistema mixto."])
        elif alb / basal >= 0.70:
            resultado.update(sistema="albanileria", r0_max=3.0)
        else:
            resultado.update(estado="pendiente", motivos=["Reparto mixto con albanileria: la clasificacion automatica no es concluyente."])
    else:
        resultado["sistema"] = clasificar_porcentaje(porcentaje)
        resultado["r0_max"] = {"portico": 8.0, "dual": 7.0, "muros_estructurales": 6.0}[resultado["sistema"]]
    return resultado


def verificar_r0(clasificacion, eje, r0, material):
    datos = (clasificacion or {}).get("direcciones", {}).get(eje, {})
    resultado = {"estado": "pendiente", "r0_usado": r0, "r0_max": datos.get("r0_max"), "motivos": []}
    if datos.get("estado") != "verificado":
        resultado["motivos"] = datos.get("motivos", ["Sistema estructural sin verificar."])
        return resultado
    if material in ("emdl", "concreto_ductilidad_limitada"):
        resultado["motivos"] = ["EMDL requiere verificar densidad, detallado y numero de pisos; el reparto no identifica ductilidad."]
        return resultado
    esperado = "albanileria" if datos["sistema"] == "albanileria" else "concreto_armado"
    if material != esperado or not math.isfinite(r0) or r0 <= 0 or r0 > datos["r0_max"] + 1e-9:
        resultado.update(estado="incompatible", motivos=[f"Sistema {datos['sistema']}: material {esperado}, R0 maximo {datos['r0_max']:g}."])
    else:
        resultado["estado"] = "compatible"
    return resultado
