"""Base de la superestructura. El nombre designa el nivel de apoyo, no el piso superior."""
from __future__ import annotations

from axis.data.plate_stories import read_story_metadata

from axis.core.exceptions import InvalidInput
from axis.data.etabs_table_reader import get_table
from axis.sismico.cortante_minima import evaluar_cortante_minima
from axis.sismico.sistema_fuerzas import normalizar


def nivel_base(sap, nombre=None):
    catalogo = read_story_metadata(sap, 1.0)
    niveles = sorted((v["elevation_cm"] / 100, n) for n, v in catalogo.items())
    primero = catalogo[niveles[0][1]]
    if primero["height_cm"] > 0:
        niveles.insert(0, (niveles[0][0] - primero["height_cm"] / 100, "Base"))
    if len(set(z for z, _ in niveles)) != len(niveles):
        raise InvalidInput("Cotas de niveles ambiguas.")
    indices = [0] if nombre is None else [i for i, (_, n) in enumerate(niveles) if n.casefold() == nombre.strip().casefold()]
    if len(indices) != 1 or indices[0] >= len(niveles) - 1:
        raise InvalidInput("Base inexistente, ambigua o sin piso superior. Niveles validos: " + ", ".join(n for _, n in niveles[:-1]))
    i = indices[0]
    z, nivel = niveles[i]
    return nivel, z, niveles[i+1][1], i == 0


def reacciones_base():
    tabla = get_table("Base Reactions", log=False, use_cache=False, preserve_units=True)
    df = normalizar(tabla, ("outputcase", "casetype", "fx", "fy"))
    return df.rename(columns={"fx": "vx", "fy": "vy"}).assign(story="Base Reactions", location="Bottom")


def minimo_reacciones(ia, ip, nivel):
    df = reacciones_base()
    estaticos, dinamicos, tablas = {}, {}, {}
    for eje in ("x", "y"):
        for prefijo, tipo, destino in (("SISMO", "linstatic", estaticos), ("SP", "linrespspec", dinamicos)):
            caso = prefijo + eje.upper()
            filas = df[df.outputcase.str.upper().eq(caso) & df.casetype.str.lower().eq(tipo)]
            if len(filas) == 1:
                destino["cortante_basal_" + eje] = filas.iloc[0]["v" + eje]
            if prefijo == "SP":
                tablas[caso] = filas
    resultado = evaluar_cortante_minima(estaticos, dinamicos, tablas, ia, ip)
    for datos in resultado.values():
        datos["piso_basal"] = nivel
        datos["fuente"] = "Base Reactions"
    return resultado
