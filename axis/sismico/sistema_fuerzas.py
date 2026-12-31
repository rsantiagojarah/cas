"""Fuerzas en un corte horizontal, conservando ejes, signos y cobertura."""
from __future__ import annotations

import numpy as np
import pandas as pd


def transformar_fuerza(matriz, componentes):
    """CSI GetTransformationMatrix: filas globales, columnas locales."""
    t = np.asarray(matriz, dtype=float).reshape(3, 3)
    f = np.asarray(componentes, dtype=float)
    if not np.isfinite(t).all() or not np.isfinite(f).all():
        raise ValueError("Matriz o fuerzas no finitas.")
    if not np.allclose(t.T @ t, np.eye(3), atol=1e-7) or not np.isclose(np.linalg.det(t), 1, atol=1e-7):
        raise ValueError("La matriz de ejes no es una rotacion valida.")
    return t @ f


def normalizar(tabla, columnas):
    if tabla is None:
        raise ValueError("Tabla no disponible.")
    df = tabla.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    faltantes = set(columnas) - set(df.columns)
    if faltantes:
        raise ValueError("Faltan columnas: " + ", ".join(sorted(faltantes)))
    return df


def filas_estaticas(tabla, caso):
    df = tabla[tabla.outputcase.astype(str).str.strip().str.casefold() == caso.casefold()].copy()
    if df.empty:
        raise ValueError(f"Sin resultados para {caso}.")
    if "casetype" not in df or not df.casetype.astype(str).str.casefold().eq("linstatic").all():
        raise ValueError(f"{caso} debe ser un caso estatico lineal, sin envolventes ni combinacion modal.")
    return df


def fuerzas_columnas(tabla, barras, caso, cota, tolerancia):
    if not barras:
        return []
    df = normalizar(tabla, ("uniquename", "outputcase", "station", "p", "v2", "v3"))
    df = filas_estaticas(df, caso)
    resultados = []
    for nombre, barra in barras.items():
        i, j = np.asarray(barra["i"], float), np.asarray(barra["j"], float)
        longitud = np.linalg.norm(j - i)
        if longitud <= tolerancia or abs(i[2] - j[2]) <= tolerancia:
            raise ValueError(f"Barra {nombre}: geometria no valida para el corte.")
        extremo_i = i[2] < j[2]
        if not min(i[2], j[2]) <= cota + tolerancia < max(i[2], j[2]):
            raise ValueError(f"Barra {nombre}: fuera del corte.")
        estacion = longitud * (cota - i[2]) / (j[2] - i[2])
        estaciones = pd.to_numeric(df.station, errors="coerce")
        seleccion = df.uniquename.astype(str).eq(str(nombre)) & np.isclose(
            estaciones, estacion, atol=tolerancia, rtol=0
        )
        filas = df[seleccion]
        if len(filas) != 1:
            raise ValueError(f"Barra {nombre}: se esperaba una fila en el corte; hay {len(filas)}.")
        fila = filas.iloc[0]
        fuerza = transformar_fuerza(barra["matrix"], [fila.p, fila.v2, fila.v3])
        # Accion del elemento sobre el lado inferior del corte: -I, +J.
        fuerza *= -1 if extremo_i else 1
        resultados.append({"elemento": str(nombre), "tipo": "columna", "material": barra["material"],
                           "fx": float(fuerza[0]), "fy": float(fuerza[1])})
    return resultados


def fuerzas_muros(tabla, muros, nudos, caso, cota, tolerancia):
    if not muros:
        return []
    df = normalizar(tabla, ("uniquename", "shellelm", "joint", "outputcase", "f1", "f2", "f3"))
    df = filas_estaticas(df, caso)
    resultados = []
    for nombre, muro in muros.items():
        filas = df[df.uniquename.astype(str).eq(str(nombre))].copy()
        if filas.empty:
            raise ValueError(f"Muro {nombre}: sin resultados nodales.")
        alturas = []
        for punto in filas.joint.astype(str):
            if punto not in nudos:
                raise ValueError(f"Nudo {punto}: faltan coordenadas o ejes locales.")
            alturas.append(nudos[punto]["z"])
        filas["z"] = alturas
        minimas = filas.groupby("shellelm").z.transform("min")
        maximas = filas.groupby("shellelm").z.transform("max")
        atraviesa = (minimas <= cota + tolerancia) & (maximas > cota + tolerancia)
        if (atraviesa & (minimas < cota - tolerancia)).any():
            raise ValueError(f"Muro {nombre}: dividir la malla en el plano de corte.")
        if (maximas > cota + tolerancia).any():
            filas = filas[atraviesa & np.isclose(alturas, cota, atol=tolerancia, rtol=0)]
        else:
            filas = filas[np.isclose(alturas, cota, atol=tolerancia, rtol=0)]
        if filas.empty or filas.duplicated(["shellelm", "joint"]).any():
            raise ValueError(f"Muro {nombre}: corte nodal ausente o duplicado.")
        total = np.zeros(3)
        for fila in filas.itertuples():
            total += transformar_fuerza(nudos[str(fila.joint)]["matrix"], [fila.f1, fila.f2, fila.f3])
        resultados.append({"elemento": str(nombre), "tipo": "muro", "material": muro["material"], "eje": muro.get("eje"),
                           "fx": float(total[0]), "fy": float(total[1])})
    return resultados
