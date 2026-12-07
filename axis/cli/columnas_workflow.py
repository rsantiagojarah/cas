"""Columnas workflow: responsabilidad extraída del módulo handlers_columnas."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.core.database import read_csv, write_csv, read_json, ELEMENT_FIELDNAMES
from axis.cli.tables import format_table
from axis.cli.columnas_common import PROCEDIMIENTO_COLUMNAS_E060, _esfuerzos_station_0, _project
from axis.cli.columnas_etabs_import import handle_columna_etabs_import
from axis.cli.columnas_magnification import handle_columna_cm, handle_columna_delta, handle_columna_esfuerzos_finales
from axis.cli.columnas_summary import handle_columna_resumen
from axis.cli.columnas_stability import handle_columna_esbeltez, handle_columna_q, handle_columna_segundo_orden
from axis.cli.columnas_verification import handle_columna_estados, handle_columna_mn, handle_columna_verificacion


def handle_columna_diseno(args: list[str]) -> str:
    """cas columna diseno -> Ejecuta todos los pasos de análisis y verificación P-M."""
    pp = _project()

    # TABLA 1: Propiedades de columnas analizadas (solo las que tienen esfuerzos Station 0)
    esfuerzos = _esfuerzos_station_0(read_csv(pp, "col_esfuerzos"))
    props = read_csv(pp, "col_props")
    if props and esfuerzos:
        un_esf = {(str(r.get("Story", "")).strip(), str(r.get("Unique_Name", "")).strip()) for r in esfuerzos}
        filas = [r for r in props if (str(r.get("Story", "")).strip(), str(r.get("Unique_Name", "")).strip()) in un_esf] or props
        for i, r in enumerate(filas):
            r["N"] = str(i + 1)
        cols_tabla1 = [
            "N",
            "Story",
            "Unique_Name",
            "k",
            "lu",
            "Ix",
            "Iy",
            "Ag",
            "Ec",
            "Bd",
            "fc",
            "fy",
        ]
        tabla1 = "TABLA 1: PROPIEDADES DE COLUMNAS ANALIZADAS\n\n" + format_table(filas, columns=cols_tabla1)
    else:
        tabla1 = "TABLA 1: PROPIEDADES DE COLUMNAS ANALIZADAS\n\n(no hay propiedades de columnas definidas)\n"

    # Encadenar el resto de pasos para mostrar todas las tablas
    outputs: list[str] = [PROCEDIMIENTO_COLUMNAS_E060, tabla1]
    outputs.append(handle_columna_q([]))
    outputs.append(handle_columna_esbeltez([]))
    outputs.append(handle_columna_segundo_orden([]))
    outputs.append(handle_columna_cm([]))
    outputs.append(handle_columna_delta([]))
    outputs.append(handle_columna_esfuerzos_finales([]))
    outputs.append(handle_columna_mn([]))
    outputs.append(handle_columna_estados([]))
    outputs.append(handle_columna_verificacion([]))
    outputs.append(handle_columna_resumen([]))
    return "\n\n".join(outputs)


def handle_columna_etabs_diseno(args: list[str]) -> str:
    """cas columna etabs-diseno [R_X] [R_Y] [diagrama_default]

    Atajo: importa desde ETABS y ejecuta diseño completo.
    Si hay diagramas pero faltan asignaciones, asigna 'diagrama_default' (o el primero
    disponible) a todas las columnas importadas.

    Requiere: ETABS abierto, propiedades (columna props), al menos un diagrama cargado.
    """
    msg_import = handle_columna_etabs_import(args)
    pp = _project()

    # Auto-asignar diagramas si faltan: usar diagrama_default o el primer nominal disponible
    esfuerzos = _esfuerzos_station_0(read_csv(pp, "col_esfuerzos"))
    asignaciones = read_csv(pp, "col_asignaciones")
    diagramas = read_json(pp, "diagramas.json") or {}
    nominales = [k.replace("_nominal", "") for k in diagramas if "_nominal" in k]

    if not nominales:
        raise InvalidInput("Sin diagramas nominales. Cargue al menos uno:\n" "  cas diagrama add <nombre> nominal <archivo.xlsx|.csv>")

    un_esf = {str(r.get("Unique_Name", "")).strip() for r in esfuerzos if r.get("Unique_Name")}
    un_asig = {str(r.get("Unique_Name", "")).strip().upper() for r in asignaciones}
    diagrama_default = args[2] if len(args) > 2 else nominales[0]
    if diagrama_default not in nominales:
        diagrama_default = nominales[0]
    ultimos_set = {k.replace("_ultimo", "") for k in diagramas if "_ultimo" in k}

    nuevos = []
    for un in un_esf:
        if not un or str(un).strip().upper() in un_asig:
            continue
        nuevos.append(
            {
                "Unique_Name": un,
                "Diagrama_Nominal": diagrama_default,
                "Diagrama_Ultimo": diagrama_default,
            }
        )

    reparadas = 0
    for r in asignaciones:
        nom = str(r.get("Diagrama_Nominal", "")).strip()
        ult = str(r.get("Diagrama_Ultimo", "")).strip()
        if nom and nom not in nominales:
            viejo = nom
            r["Diagrama_Nominal"] = diagrama_default
            if not ult or ult == viejo or ult not in ultimos_set:
                r["Diagrama_Ultimo"] = diagrama_default
            reparadas += 1
        elif ult and ult not in ultimos_set and ult not in nominales:
            r["Diagrama_Ultimo"] = str(r.get("Diagrama_Nominal", diagrama_default)).strip() or diagrama_default
            reparadas += 1

    fieldnames = ELEMENT_FIELDNAMES.get("col_asignaciones", ["Unique_Name", "Diagrama_Nominal", "Diagrama_Ultimo"])
    if nuevos:
        asignaciones = asignaciones + nuevos
    if nuevos or reparadas:
        write_csv(pp, asignaciones, "col_asignaciones", fieldnames)
    if nuevos:
        msg_import += f"\n\nAuto-asignacion: {len(nuevos)} columnas -> diagrama '{diagrama_default}'"
    if reparadas:
        msg_import += (
            f"\n\nAsignaciones reparadas: diagramas inexistentes -> '{diagrama_default}' "
            f"(revise con 'cas columna asignar' si cada columna requiere otra seccion)."
        )

    msg_diseno = handle_columna_diseno([])
    return msg_import + "\n\n" + msg_diseno
