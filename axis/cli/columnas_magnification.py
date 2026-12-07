"""Columnas magnification: responsabilidad extraída del módulo handlers_columnas."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.core.database import read_csv, read_results_csv, write_results_csv
from axis.cli.tables import format_table
from axis.cli.columnas_common import _DELTA_HEADER_MAP, _esfuerzos_station_0, _project


def handle_columna_cm(args: list[str]) -> str:
    """cas columna cm -> Calcula factor Cm por columna. Solo columnas con propiedades."""
    pp = _project()
    # Todas las stations para M1/M2 en extremos (como Diseño_Columnas)
    esfuerzos = read_csv(pp, "col_esfuerzos")
    segundo_orden = read_results_csv(pp, "columnas/segundo_orden.csv")
    props = read_csv(pp, "col_props")

    if not esfuerzos:
        raise InvalidInput("Sin esfuerzos.")
    if not segundo_orden:
        raise InvalidInput("Sin datos de segundo orden. Ejecute 'cas columna segundo-orden'.")
    if not props:
        raise InvalidInput("Sin propiedades. Use 'cas columna props ...'.")

    props_unique = {str(r.get("Unique_Name", "")).strip() for r in props}
    from axis.columnas.analysis import compute_cm

    results = compute_cm(esfuerzos, segundo_orden)
    results = [r for r in results if str(r.get("Unique_Name", "")).strip() in props_unique]

    if not results:
        return "No se pudieron calcular factores Cm para columnas con propiedades."

    write_results_csv(pp, "columnas/cm.csv", results)

    for i, r in enumerate(results):
        r["N"] = str(i + 1)
    cols = ["N", "Story", "Unique_Name", "M1_X", "M2_X", "Cm_X", "M1_Y", "M2_Y", "Cm_Y"]
    return (
        "PASO 4: Factor Cm\n"
        "  Cm = 0.6 + 0.4*(M1/M2), limitado [0.4, 1.0]\n\n"
        + format_table(results, columns=cols)
        + "\n\nResultados guardados en results/columnas/cm.csv"
    )


def handle_columna_delta(args: list[str]) -> str:
    """cas columna delta -> Calcula factor de amplificacion delta."""
    pp = _project()
    props = read_csv(pp, "col_props")
    cm_results = read_results_csv(pp, "columnas/cm.csv")
    esfuerzos = _esfuerzos_station_0(read_csv(pp, "col_esfuerzos"))
    segundo_orden = read_results_csv(pp, "columnas/segundo_orden.csv")

    if not props:
        raise InvalidInput("Sin propiedades de columnas.")
    if not cm_results:
        raise InvalidInput("Sin datos de Cm. Ejecute 'cas columna cm'.")
    if not esfuerzos:
        raise InvalidInput("Sin esfuerzos.")
    if not segundo_orden:
        segundo_orden = []

    from axis.columnas.analysis import compute_delta

    results = compute_delta(props, cm_results, esfuerzos, segundo_orden)

    if not results:
        return "No se pudieron calcular factores delta."

    write_results_csv(pp, "columnas/delta.csv", results)

    for i, r in enumerate(results):
        r["N"] = str(i + 1)
    cols = ["N", "Story", "Unique_Name", "Pu", "EI_X", "Pc_X", "Cm_X", "Delta_X", "EI_Y", "Pc_Y", "Cm_Y", "Delta_Y"]
    return (
        "PASO 5: Factor de Amplificacion Delta\n"
        "  EI = (0.4*Ec*I)/(1+Bd)  [Iy para dir X, Ix para dir Y]\n"
        "  Pc = pi^2*EI/(k*lu)^2\n"
        "  delta = Cm/(1-0.75*Pu/Pc) >= 1.0\n"
        "  Pu y Pc en kg (P de esfuerzos en Tn x 1000).\n\n"
        + format_table(results, columns=cols, header_map=_DELTA_HEADER_MAP)
        + "\n\nResultados guardados en results/columnas/delta.csv"
    )


def handle_columna_esfuerzos_finales(args: list[str]) -> str:
    """cas columna esfuerzos-fin -> Amplifica momentos con delta. Solo columnas con propiedades."""
    pp = _project()
    esfuerzos = _esfuerzos_station_0(read_csv(pp, "col_esfuerzos"))
    delta_results = read_results_csv(pp, "columnas/delta.csv")
    props = read_csv(pp, "col_props")

    if not esfuerzos:
        raise InvalidInput("Sin esfuerzos.")
    if not delta_results:
        raise InvalidInput("Sin datos de delta. Ejecute 'cas columna delta'.")
    if not props:
        raise InvalidInput("Sin propiedades. Use 'cas columna props ...'.")

    props_unique = {str(r.get("Unique_Name", "")).strip() for r in props}
    from axis.columnas.analysis import compute_final_forces

    results = compute_final_forces(esfuerzos, delta_results)
    results = [r for r in results if str(r.get("Unique_Name", "")).strip() in props_unique]
    # Solo salida Station 0 (por si en algún flujo entraron más stations)
    results = _esfuerzos_station_0(results)

    if not results:
        return "No se pudieron calcular esfuerzos finales para columnas con propiedades (Station 0)."

    write_results_csv(pp, "columnas/esfuerzos_finales.csv", results)

    for i, r in enumerate(results):
        r["N"] = str(i + 1)
    cols = ["N", "Story", "Unique_Name", "Station", "Output_Case", "Step_Type", "P", "M2", "M3"]
    return (
        "PASO 6: Esfuerzos Finales Amplificados\n"
        "  M2_final = M2 * Delta_Y\n"
        "  M3_final = M3 * Delta_X\n\n"
        + format_table(results, columns=cols)
        + "\n\nResultados guardados en results/columnas/esfuerzos_finales.csv"
    )
