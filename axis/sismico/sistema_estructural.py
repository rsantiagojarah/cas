"""Unica implementacion de clasificacion, compartida por ambos flujos E.030."""
from __future__ import annotations

from axis.sismico.sistema_fuerzas import fuerzas_columnas, fuerzas_muros, filas_estaticas
from axis.sismico.sistema_clasificacion import evaluar_reparto, clasificar_porcentaje


def clasificar_datos_sistema(datos, basales=None):
    resultado = {"nivel_base": datos.get("nivel_base"), "direcciones": {}, "story": datos["story"], "cota": datos["cota"],
                 "materiales": datos.get("materiales", {}), "unidad_fuerza": "tonf"}
    for eje, caso in (("x", "SISMOX"), ("y", "SISMOY")):
        try:
            df = filas_estaticas(datos["story_forces"], caso)
            df = df[df.story.astype(str).eq(datos["story"]) & df.location.astype(str).str.casefold().eq("bottom")]
            if len(df) != 1:
                raise ValueError(f"{caso}: cortante basal ausente o ambiguo.")
            basal = float(df.iloc[0]["v" + eje])
            if basales and basales.get(eje) is not None:
                if abs(abs(float(basales[eje])) - abs(basal)) > max(0.001, abs(basal) * 1e-6):
                    raise ValueError("El basal suministrado no corresponde al caso y nivel verificados.")
            args = (caso, datos["cota"], datos["tolerancia_z"])
            columnas = fuerzas_columnas(datos["columnas"], datos["barras"], *args)
            muros = fuerzas_muros(datos["fuerzas_muros"], datos["muros"], datos["nudos"], *args)
            evaluacion = evaluar_reparto(columnas + muros, basal, eje)
            desconocidos = [n for n, m in datos.get("materiales", {}).items() if m["familia"] == "desconocido"]
            if evaluacion["estado"] == "pendiente" and desconocidos:
                evaluacion["motivos"].append("Materiales ETABS sin familia estructural: " + ", ".join(desconocidos))
        except (ValueError, KeyError, TypeError) as exc:
            evaluacion = {"estado": "pendiente", "sistema": None, "motivos": [str(exc)]}
        evaluacion.update(caso=caso, story=datos["story"])
        resultado["direcciones"][eje] = evaluacion
        for clave, origen in (("sistema", "sistema"), ("cortante_basal", "basal"), ("cortante_columnas", "columnas"),
                              ("cortante_muros", "muros"), ("pct_porticos", "pct_columnas"), ("porcentaje_muros", "pct_muros")):
            resultado[f"{clave}_{eje}"] = evaluacion.get(origen)
    return resultado


def clasificar_sistema_estructural_etabs(cortante_basal_x=None, cortante_basal_y=None, story_cortante=None,
                                       log=True, materiales_muros=None):
    from axis.data.etabs_sistema import leer_datos_sistema

    try:
        datos = leer_datos_sistema(story_cortante, log, materiales_muros)
        return clasificar_datos_sistema(datos, {"x": cortante_basal_x, "y": cortante_basal_y})
    except Exception as exc:
        if log:
            print(f"Clasificacion pendiente: {exc}")
        return {"direcciones": {eje: {"estado": "pendiente", "sistema": None, "motivos": [str(exc)]}
                                for eje in ("x", "y")}}
