"""Presentacion del control preliminar de areas en CAS 2026."""
from dataclasses import asdict

from axis.cli.tables import format_table
from axis.core.exceptions import InvalidInput
from axis.data.etabs_areas_verticales import leer_areas_verticales
from axis.sismico.irregular_areas import comparar_areas
from axis.sismico.irregularidades_persistencia import guardar_analisis, actualizar_analisis


def resistencia_por_areas(path, sentido, edit_id, store):
    try:
        modelo, elementos, notas = leer_areas_verticales()
        resultados, avisos = comparar_areas(elementos, sentido)
    except ValueError as exc:
        raise InvalidInput(str(exc)) from exc
    notas = notas + avisos
    filas = [
        {"Familia": r["tipo"], "Material": r["material"],
         "Cotas m": "/".join(f"{r[k]:g}" for k in ("z0", "z1", "z2")),
         "N/Nsup": f"{r['cantidad']}/{r['cantidad_sup']}",
         "Ai m2": f"{r['area']:.4f}", "Asup m2": f"{r['area_sup']:.4f}",
         "Ai/Asup": "-" if r["ratio"] is None else f"{r['ratio']:.4f}", "Indicador": r["estado"]}
        for r in resultados
    ]
    meta = dict(metodo="areas_preliminares", modelo=modelo, avisos=notas, resultados=resultados)
    datos = [asdict(e) for e in elementos]
    args = ("resistencia", sentido, datos, None, "Ia", filas)
    if edit_id:
        actualizar_analisis(path, edit_id, *args, metadata=meta, store_name=store)
    else:
        edit_id = guardar_analisis(path, *args, metadata=meta, store_name=store)
    return "\n".join([
        f"Resistencia {sentido} | Comparacion preliminar de areas | {modelo}",
        "Cotas en metros: inicio, division y fin de los dos tramos comparados.",
        format_table(filas, decimal_places=4), *notas,
        "Ia pendiente. Las areas brutas no demuestran capacidad. Usar resistencias manuales para clasificar.",
        f"Guardado (id: {edit_id})",
    ])
