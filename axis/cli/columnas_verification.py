"""Columnas verification: responsabilidad extraída del módulo handlers_columnas."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.core.database import read_csv, read_results_csv, write_results_csv, read_json
from axis.cli.tables import format_table
from axis.cli.columnas_common import _project


def handle_columna_mn(args: list[str]) -> str:
    """cas columna mn -> Calcula momentos nominales Mn2 y Mn3. Solo columnas con propiedades."""
    pp = _project()
    esfuerzos_fin = read_results_csv(pp, "columnas/esfuerzos_finales.csv")
    asignaciones = read_csv(pp, "col_asignaciones")
    diagramas = read_json(pp, "diagramas.json") or {}
    props = read_csv(pp, "col_props")

    if not esfuerzos_fin:
        raise InvalidInput("Sin esfuerzos finales. Ejecute 'cas columna esfuerzos-fin'.")
    if not asignaciones:
        raise InvalidInput("Sin asignaciones de diagramas. Use 'cas columna asignar ...'.")
    if not props:
        raise InvalidInput("Sin propiedades. Use 'cas columna props ...'.")

    props_unique = {str(r.get("Unique_Name", "")).strip() for r in props}
    nominales = {k.replace("_nominal", ""): v for k, v in diagramas.items() if "_nominal" in k}
    if not nominales:
        raise InvalidInput("Sin diagramas nominales. Use 'cas columna diagrama ...'.")

    from axis.columnas.analysis import compute_nominal_moments

    results = compute_nominal_moments(esfuerzos_fin, asignaciones, nominales)
    results = [r for r in results if str(r.get("Unique_Name", "")).strip() in props_unique]

    if not results:
        un_esf = {str(r.get("Unique_Name", "")).strip() for r in esfuerzos_fin}
        un_asig = {str(r.get("Unique_Name", "")).strip() for r in asignaciones}
        nom_asig = {str(r.get("Diagrama_Nominal", "")).strip() for r in asignaciones if r.get("Diagrama_Nominal")}
        diag_faltantes = sorted(nom_asig - set(nominales.keys()))
        sin_cruce = sorted(un_esf - un_asig)
        sin_props = sorted((un_esf & un_asig) - props_unique)
        lines = ["No se calcularon momentos nominales. Causas posibles:"]
        if diag_faltantes:
            lines.append(
                "  1) Diagrama_Nominal asignado no esta cargado en diagramas.json.\n"
                f"     Faltan en BD: {diag_faltantes}\n"
                f"     Diagramas disponibles: {sorted(nominales.keys())}\n"
                "     Solucion: cas diagrama add <nombre> nominal <archivo>\n"
                "     o reasignar: cas columna asignar-bulk --todas P1"
            )
        if sin_cruce:
            lines.append(
                "  2) Columnas con esfuerzos sin asignacion de diagrama.\n"
                f"     Sin asignar: {sin_cruce[:15]}{'...' if len(sin_cruce) > 15 else ''}\n"
                "     Solucion: cas columna asignar-bulk --faltantes <Diagrama>"
            )
        if sin_props:
            lines.append(
                "  3) Columnas con esfuerzos/asignacion pero sin fila en col_props.\n"
                f"     Sin propiedades: {sin_props[:15]}{'...' if len(sin_props) > 15 else ''}\n"
                "     Solucion: cas columna props ... para esas columnas."
            )
        if len(lines) == 1:
            lines.append(
                "  Revise asignaciones, diagramas y col_props.\n"
                f"     Esfuerzos: {len(un_esf)} columnas | Asignaciones: {len(un_asig)} | Props: {len(props_unique)}"
            )
        raise InvalidInput("\n".join(lines))

    write_results_csv(pp, "columnas/momentos_nominales.csv", results)

    for i, r in enumerate(results):
        r["N"] = str(i + 1)
    cols = ["N", "Story", "Unique_Name", "Load_Case", "Step_Type", "Mn2_Inf", "Mn3_Inf", "Mn2_Sup", "Mn3_Sup"]
    return (
        "PASO 7: Momentos Nominales\n\n"
        + format_table(results, columns=cols)
        + "\n\nResultados guardados en results/columnas/momentos_nominales.csv"
    )


def handle_columna_estados(args: list[str]) -> str:
    """cas columna estados -> Estados sismicos combinados."""
    pp = _project()
    mn_results = read_results_csv(pp, "columnas/momentos_nominales.csv")

    if not mn_results:
        raise InvalidInput("Sin momentos nominales. Ejecute 'cas columna mn'.")

    from axis.columnas.analysis import compute_seismic_states

    results = compute_seismic_states(mn_results)

    if not results:
        return "No se pudieron generar estados sismicos."

    write_results_csv(pp, "columnas/estados_sismicos.csv", results)

    for i, r in enumerate(results):
        r["N"] = str(i + 1)
    cols = ["N", "Story", "Unique_Name", "Load_Case", "Mn2_Inf", "Mn2_Sup", "Mn3_Inf", "Mn3_Sup"]
    return (
        "PASO 8: Estados Sismicos Combinados\n"
        "  Sismicos: Estado 1 (Mn Inf Max + Mn Sup Min) y Estado 2 (inv.)\n"
        "  No sismicos: momentos en valor absoluto\n\n"
        + format_table(results, columns=cols)
        + "\n\nResultados guardados en results/columnas/estados_sismicos.csv"
    )


def handle_columna_verificacion(args: list[str]) -> str:
    """cas columna verificacion -> Verificacion P-M. Solo columnas con propiedades."""
    pp = _project()
    esfuerzos_fin = read_results_csv(pp, "columnas/esfuerzos_finales.csv")
    asignaciones = read_csv(pp, "col_asignaciones")
    diagramas = read_json(pp, "diagramas.json") or {}
    props = read_csv(pp, "col_props")

    if not esfuerzos_fin:
        raise InvalidInput("Sin esfuerzos finales. Ejecute 'cas columna esfuerzos-fin'.")
    if not asignaciones:
        raise InvalidInput("Sin asignaciones. Use 'cas columna asignar ...'.")
    if not props:
        raise InvalidInput("Sin propiedades. Use 'cas columna props ...'.")

    props_unique = {str(r.get("Unique_Name", "")).strip() for r in props}
    nominales = {k.replace("_nominal", ""): v for k, v in diagramas.items() if "_nominal" in k}
    ultimos = {k.replace("_ultimo", ""): v for k, v in diagramas.items() if "_ultimo" in k}

    if not ultimos and not nominales:
        raise InvalidInput("Sin diagramas. Use 'cas columna diagrama ...'.")

    from axis.columnas.analysis import compute_pm_verification, _ratio_float

    results = compute_pm_verification(esfuerzos_fin, asignaciones, nominales, ultimos)
    results = [r for r in results if str(r.get("Unique_Name", "")).strip() in props_unique]

    if not results:
        return "No se pudieron generar resultados de verificacion P-M."

    results.sort(key=lambda r: -_ratio_float(r.get("Ratio", 0)))

    write_results_csv(pp, "columnas/verificacion_pm.csv", results)

    for i, r in enumerate(results):
        r["N"] = str(i + 1)
    cols = [
        "N",
        "Story",
        "Unique_Name",
        "Load_Case",
        "Pu",
        "M2",
        "M3",
        "Mu_Equiv",
        "Cap_Ultima",
        "Ratio",
        "Cumple",
    ]
    fuera = [r for r in results if r.get("P_En_Rango") == "No"]
    nota = ""
    if fuera:
        nota = (
            f"\n\n  ATENCION: {len(fuera)} combinacion(es) con Pu fuera del rango del diagrama "
            f"(se ven fuera de la superficie en el grafico 3D). Ratio = inf, Cumple = No.\n"
            "  Revise el diagrama SAP o la demanda axial; el caso critico por traccion/compresion "
            "extrema suele ser el que aparece en la punta del diagrama."
        )
    return (
        "PASO 9: Verificacion P-M (Flexocompresion)\n"
        "  Ordenado por Ratio descendente.\n\n"
        + format_table(results, columns=cols)
        + nota
        + "\n\nResultados guardados en results/columnas/verificacion_pm.csv"
    )
