"""Lectura del corte basal sin suponer nombres de pisos ni orientaciones."""
from __future__ import annotations

import numpy as np

from axis.data.etabs_connection import conectar_con_etabs
from axis.data.etabs_table_reader import get_table
from axis.sismico.sistema_fuerzas import normalizar


def _salida(resultado, contexto):
    if resultado is None or resultado[-1] != 0:
        raise ValueError(f"ETABS no pudo leer {contexto}.")
    return resultado


def matriz_nudo(sap, nombre):
    matriz = np.asarray(_salida(sap.PointObj.GetTransformationMatrix(nombre), f"ejes del nudo {nombre}")[0], float)
    if matriz.size == 9 and np.all(matriz == 0):
        # ETABS 19 devuelve ceros para ciertos puntos con ejes basicos.
        # Reconstruir solo si GetLocalAxes confirma que no son ejes avanzados.
        ejes = _salida(sap.PointObj.GetLocalAxes(nombre), f"angulos del nudo {nombre}")
        if len(ejes) != 5 or ejes[3]:
            raise ValueError(f"Nudo {nombre}: matriz no disponible para ejes avanzados.")
        a, b, c = np.deg2rad(ejes[:3])
        rz = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
        ry = np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
        rx = np.array([[1, 0, 0], [0, np.cos(c), -np.sin(c)], [0, np.sin(c), np.cos(c)]])
        matriz = (rz @ ry @ rx).reshape(-1)
    return matriz


def leer_datos_sistema(story=None, log=False, materiales_muros=None):
    conexion = conectar_con_etabs()
    if conexion is None:
        raise ValueError("No se pudo conectar con ETABS.")
    sap = conexion[0]
    unidades = sap.GetPresentUnits()
    try:
        if sap.SetPresentUnits(12) != 0:
            raise ValueError("No se pudieron fijar unidades tonf, m, C para el corte.")
        return _leer(sap, story, log, materiales_muros or {})
    finally:
        if sap.SetPresentUnits(unidades) != 0:
            raise ValueError("No se pudieron restaurar las unidades de ETABS.")


def _leer(sap, story, log, materiales_muros):
    def tabla(nombre, columnas):
        return normalizar(get_table(nombre, log=log, use_cache=False), columnas)

    puntos = tabla("Point Object Connectivity", ("uniquename", "x", "y", "z"))
    puntos = {str(r.uniquename): [float(r.x), float(r.y), float(r.z)] for r in puntos.itertuples()}
    columnas = tabla("Column Object Connectivity", ("uniquename", "story", "uniquepti", "uniqueptj"))
    paredes = tabla("Wall Object Connectivity", ("uniquename", "story", "uniquept1", "uniquept2", "uniquept3", "uniquept4"))
    objetos = []
    for r in columnas.itertuples():
        objetos.append((str(r.story), min(puntos[str(r.uniquepti)][2], puntos[str(r.uniqueptj)][2])))
    for r in paredes.itertuples():
        objetos.append((str(r.story), min(puntos[str(getattr(r, f"uniquept{k}"))][2] for k in range(1, 5))))
    if story is not None:
        objetos = [r for r in objetos if r[0].strip().casefold() == story.strip().casefold()]
    if not objetos:
        raise ValueError("No hay elementos verticales para identificar el nivel de corte.")
    cota = min(r[1] for r in objetos)
    candidatos = {s for s, z in objetos if abs(z - cota) < 1e-6}
    if len(candidatos) != 1:
        raise ValueError("Nivel basal ambiguo: indique el piso de corte.")
    story = candidatos.pop()
    columnas = columnas[columnas.story.astype(str).eq(story)]
    paredes = paredes[paredes.story.astype(str).eq(story)]
    materiales = {}

    def material(nombre):
        if nombre not in materiales:
            tipo = _salida(sap.PropMaterial.GetTypeOAPI(nombre), f"material {nombre}")[0]
            familia = {1: "acero", 2: "concreto_armado", 8: "albanileria"}.get(tipo, "desconocido")
            declarado = materiales_muros.get(nombre)
            if declarado is not None:
                if declarado not in ("concreto_armado", "albanileria", "acero"):
                    raise ValueError(f"Declaracion no valida para el material {nombre}.")
                if familia != "desconocido" and familia != declarado:
                    raise ValueError(f"Declaracion contradice el tipo ETABS del material {nombre}.")
                familia = declarado
            materiales[nombre] = {"familia": familia, "tipo_etabs": int(tipo), "declarado": declarado is not None}
        return materiales[nombre]["familia"]

    barras = {}
    for r in columnas.itertuples():
        nombre = str(r.uniquename)
        seccion = _salida(sap.FrameObj.GetSection(nombre), f"seccion {nombre}")[0]
        mat = _salida(sap.PropFrame.GetMaterial(seccion), f"material de {seccion}")[0]
        override = _salida(sap.FrameObj.GetMaterialOverwrite(nombre), f"sobrescritura de material {nombre}")[0]
        if override and str(override).casefold() not in ("default", "none"):
            mat = override
        barras[nombre] = {"i": puntos[str(r.uniquepti)], "j": puntos[str(r.uniqueptj)],
                          "matrix": _salida(sap.FrameObj.GetTransformationMatrix(nombre), f"ejes {nombre}")[0],
                          "material": material(mat)}
    asignaciones = tabla("Area Assignments - Section Properties", ("uniquename", "sectprop"))
    asignaciones = asignaciones.set_index("uniquename").sectprop.to_dict()
    muros = {}
    for r in paredes.itertuples():
        nombre = str(r.uniquename)
        seccion = str(asignaciones[nombre])
        mat = _salida(sap.PropArea.GetWall(seccion), f"muro {seccion}")[2]
        override = _salida(sap.AreaObj.GetMaterialOverwrite(nombre), f"sobrescritura de material {nombre}")[0]
        if override and str(override).casefold() not in ("default", "none"):
            mat = override
        muros[nombre] = {"material": material(mat), "nombre_material": mat}
    fuerzas_muros = tabla("Element Joint Forces - Shells", ("uniquename", "outputcase", "joint")) if muros else None
    nudos = {}
    if muros:
        geometria = tabla("Objects and Elements - Joints", ("elmname", "globalz"))
        alturas = {str(r.elmname): float(r.globalz) for r in geometria.itertuples()}
        filas = fuerzas_muros[fuerzas_muros.uniquename.astype(str).isin(muros)]
        for nombre in filas.joint.astype(str).unique():
            if nombre not in alturas:
                raise ValueError(f"Nudo analitico {nombre}: sin cota.")
            matriz = np.eye(3).reshape(-1)
            if abs(alturas[nombre] - cota) < 1e-6:
                matriz = matriz_nudo(sap, nombre)
            nudos[nombre] = {"z": alturas[nombre], "matrix": matriz}
    return {"story": story, "cota": cota, "tolerancia_z": 1e-6, "barras": barras, "muros": muros,
            "nudos": nudos, "materiales": materiales,
            "columnas": tabla("Element Forces - Columns", ("uniquename", "outputcase")) if barras else None,
            "fuerzas_muros": fuerzas_muros,
            "story_forces": tabla("Story Forces", ("story", "outputcase", "location", "vx", "vy"))}
