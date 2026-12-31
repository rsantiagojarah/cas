"""Lectura COM en unidades presentes. Solo columnas verticales y muros rectangulares ortogonales."""
from functools import lru_cache

from axis.data.etabs_connection import conectar_con_etabs
from axis.sismico.irregular_areas import ElementoVertical


def _datos(resultado, contexto):
    if not resultado or resultado[-1] != 0:
        raise ValueError(f"ETABS no pudo leer {contexto}.")
    return resultado[:-1]


def leer_areas_verticales():
    conexion = conectar_con_etabs(preserve_units=True)
    if not conexion:
        raise ValueError("Abra el modelo en ETABS.")
    return extraer_verticales(conexion[0])


def extraer_verticales(sap):
    unidad = _datos(sap.GetPresentUnits_2(), "unidades")[1]
    escala = {1: 0.0254, 2: 0.3048, 3: 1e-6, 4: 0.001, 5: 0.01, 6: 1.0}.get(unidad)
    if not escala:
        raise ValueError("Unidad de longitud desconocida.")
    modelo = sap.GetModelFilename()
    elementos = []
    avisos = set()

    @lru_cache(None)
    def punto(nombre):
        xyz = _datos(sap.PointObj.GetCoordCartesian(nombre), f"nudo {nombre}")
        return tuple(round(v * escala, 6) for v in xyz)

    @lru_cache(None)
    def columna(sec):
        area = _datos(sap.PropFrame.GetSectProps(sec), sec)[0]
        material = _datos(sap.PropFrame.GetMaterial(sec), sec)[0]
        return material, area * escala ** 2

    @lru_cache(None)
    def muro(sec):
        datos = _datos(sap.PropArea.GetWall(sec), sec)
        return datos[2], datos[3] * escala

    def material(obj, nombre, predeterminado):
        cambio, codigo = obj.GetMaterialOverwrite(nombre)
        if codigo:
            avisos.add("ETABS no confirmo todas las sobrescrituras de material. Verificar materiales de seccion.")
            return predeterminado
        return cambio if cambio and cambio.lower() not in ("none", "default") else predeterminado

    for obj, tipo in ((sap.FrameObj, "Columna"), (sap.AreaObj, "Muro")):
        cantidad, nombres = _datos(obj.GetNameList(), tipo)
        if cantidad != len(nombres or []):
            raise ValueError(f"Listado incompleto de {tipo}.")
        for nombre in nombres or []:
            orientacion = _datos(obj.GetDesignOrientation(nombre), nombre)[0]
            if tipo == "Columna" and orientacion == 3:
                avisos.add("Hay diagonales. Verificar su aporte lateral por separado.")
            if orientacion != 1:
                continue
            if tipo == "Columna":
                sec, auto = _datos(obj.GetSection(nombre), nombre)
                if auto and auto.lower() != "none":
                    raise ValueError(f"Columna {nombre} con seccion automatica.")
                a, b = (punto(i) for i in _datos(obj.GetPoints(nombre), nombre))
                if a[:2] != b[:2]:
                    raise ValueError(f"Columna inclinada {nombre}. Revisar manualmente.")
                z0, z1 = sorted((a[2], b[2]))
                mat, area = columna(sec)
                eje = "XY"
            else:
                if _datos(obj.GetOpening(nombre), nombre)[0]:
                    raise ValueError(f"Abertura de muro {nombre}. Revisar seccion neta manualmente.")
                sec = _datos(obj.GetProperty(nombre), nombre)[0]
                mat, espesor = muro(sec)
                pts = [punto(i) for i in _datos(obj.GetPoints(nombre), nombre)[1]]
                xs, ys, zs = (sorted(set(v)) for v in zip(*pts))
                if len(set(pts)) != 4 or len(zs) != 2 or sorted([len(xs), len(ys)]) != [1, 2]:
                    raise ValueError(f"Muro {nombre} oblicuo o irregular. Revisar manualmente.")
                z0, z1 = zs
                eje = "X" if len(xs) == 2 else "Y"
                area = espesor * (xs[-1] - xs[0] + ys[-1] - ys[0])
            mat = material(obj, nombre, mat)
            elementos.append(ElementoVertical(nombre, tipo, mat, sec, eje, z0, z1, area))
    if unidad != _datos(sap.GetPresentUnits_2(), "unidades")[1] or modelo != sap.GetModelFilename():
        raise ValueError("Cambio de modelo o unidad durante la lectura.")
    return modelo, elementos, sorted(avisos)
