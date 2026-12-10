"""Catálogo ETABS para el asistente; solo consulta definiciones y unidades actuales."""

import math

from axis.data.plate_stories import read_story_metadata


def name_list(provider):
    count, values, code = provider.GetNameList()
    names = list(values or [])[:count]
    if code != 0 or count != len(names) or any(not isinstance(name, str) or not name.strip() for name in names):
        raise ValueError("ETABS devolvió un catálogo de nombres incompleto.")
    return names


def read_setup_catalog(sap=None):
    from axis.data.plate_forces import CSI_UNITS, LENGTH_M

    if sap is None:
        from axis.data.etabs_connection import conectar_con_etabs

        connection = conectar_con_etabs(preserve_units=True)
        if connection is None:
            raise ValueError("ETABS no disponible. Puede completar el asistente con datos manuales.")
        sap = connection[0]
    units = int(sap.GetPresentUnits())
    model, locked = sap.GetModelFilename(), bool(sap.GetModelIsLocked())
    if units not in CSI_UNITS:
        raise ValueError("Unidades de ETABS no reconocidas.")
    factor = LENGTH_M[CSI_UNITS[units][1]]
    stories = read_story_metadata(sap, factor)
    piers = {}
    for pier in name_list(sap.PierLabel):
        values = sap.PierLabel.GetSectionProperties(pier)
        if len(values) != 17 or values[-1] != 0 or values[0] < 1:
            raise ValueError(f"No se pudieron leer los pisos del pier {pier}; no se asignan pisos supuestos.")
        count = values[0]
        if any(len(values[k]) != count for k in (1, 5, 6)):
            raise ValueError(f"Geometría nativa incompleta para {pier}.")
        floors = {}
        for i, name in enumerate(values[1]):
            if name not in stories:
                raise ValueError(f"Piso del pier ausente del catálogo: {name}.")
            dimensions = [float(values[k][i]) * factor * 100 for k in (5, 6)]
            floors[name] = {"dimensions_cm": dimensions} if all(math.isfinite(v) and v > 0 for v in dimensions) else {}
        piers[pier] = floors
    combinations, cases = name_list(sap.RespCombo), name_list(sap.LoadCases)
    if not piers or not combinations:
        raise ValueError("El modelo necesita piers y combinaciones definidos para preparar el diseño.")
    if (int(sap.GetPresentUnits()), sap.GetModelFilename(), bool(sap.GetModelIsLocked())) != (units, model, locked):
        raise ValueError("El estado del modelo cambió durante la lectura; repita el asistente.")
    order = sorted(stories, key=lambda name: stories[name]["elevation_cm"])
    return {"model": model, "stories": stories, "order": order, "piers": piers, "combinations": combinations, "cases": cases}
