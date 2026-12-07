"""Columnas stability: responsabilidad extraída del módulo handlers_columnas."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.core.database import read_csv, read_results_csv, write_results_csv
from axis.cli.tables import format_table
from axis.cli.columnas_common import _col_results_dir, _project


def handle_columna_q(args: list[str]) -> str:
    """cas columna q -> Calcula indice de estabilidad Q por piso."""
    pp = _project()
    forces = read_csv(pp, "col_story_forces")
    drifts = read_csv(pp, "col_drifts")
    heights = read_csv(pp, "col_alturas")

    if not forces:
        raise InvalidInput("Sin story forces. Use 'cas columna story-forces ...'.")
    if not drifts:
        raise InvalidInput("Sin story drifts. Use 'cas columna drifts ...'.")
    if not heights:
        raise InvalidInput("Sin alturas. Use 'cas columna alturas ...'.")

    factor_r = read_csv(pp, "col_factor_r")
    r_x = float(factor_r[0]["R_X"]) if factor_r else 8.0
    r_y = float(factor_r[0]["R_Y"]) if factor_r else 8.0

    from axis.columnas.analysis import compute_q_table

    results = compute_q_table(forces, drifts, heights, r_x, r_y)

    if not results:
        return "No se pudieron calcular valores de Q."

    _col_results_dir(pp)
    write_results_csv(pp, "columnas/q_analysis.csv", results)

    for i, r in enumerate(results):
        r["N"] = str(i + 1)
    cols = ["N", "Story", "Direction", "Pu", "Vus", "Drift_R", "Q", "Classification"]
    return (
        "PASO 1: Indice de Estabilidad Q\n"
        "  Drift_R = Drift * 0.75 * R\n"
        "  Q = (Pu * Drift_R) / Vus\n"
        "  Q <= 0.06 -> Arriostrado; Q > 0.06 -> No arriostrado\n\n"
        + format_table(results, columns=cols)
        + f"\n\nResultados guardados en results/columnas/q_analysis.csv"
    )


def handle_columna_esbeltez(args: list[str]) -> str:
    """cas columna esbeltez -> Calcula M1, M2 y curvatura por columna.
    Usa stations extremas (mín y máx) como Diseño_Columnas; resto del flujo igual.
    Solo se listan columnas que tienen propiedades definidas (col_props).
    """
    pp = _project()
    # Paso 2: todas las stations para hallar M1/M2 en extremos (como Diseño_Columnas)
    esfuerzos = read_csv(pp, "col_esfuerzos")
    alturas = read_csv(pp, "col_alturas")
    props = read_csv(pp, "col_props")

    if not esfuerzos:
        raise InvalidInput("Sin esfuerzos. Use 'cas columna esfuerzos ...'.")
    if not alturas:
        raise InvalidInput("Sin alturas. Use 'cas columna alturas ...'.")
    if not props:
        raise InvalidInput("Sin propiedades de columnas. Use 'cas columna props ...'.")

    props_unique = {str(r.get("Unique_Name", "")).strip() for r in props}

    from axis.columnas.analysis import compute_slenderness

    results = compute_slenderness(esfuerzos, alturas)
    results = [r for r in results if str(r.get("Unique_Name", "")).strip() in props_unique]

    if not results:
        return "No se pudieron calcular momentos extremos para columnas con propiedades."

    _col_results_dir(pp)
    write_results_csv(pp, "columnas/esbeltez.csv", results)

    for i, r in enumerate(results):
        r["N"] = str(i + 1)
    cols = ["N", "Story", "Unique_Name", "M1_X", "M2_X", "M1_Y", "M2_Y", "Curvatura_X", "Curvatura_Y"]
    return (
        "PASO 2: Momentos Extremos (Esbeltez)\n"
        "  M1 = menor |M| con signo; M2 = mayor |M| con signo (stations extremas)\n"
        "  Combinacion critica: max(34 - 12*M1/M2)\n"
        "  Curvatura: Simple (un signo) | Doble (+ y -)\n\n"
        + format_table(results, columns=cols)
        + "\n\nResultados guardados en results/columnas/esbeltez.csv"
    )


def handle_columna_segundo_orden(args: list[str]) -> str:
    """cas columna segundo-orden -> Evalua si se ignoran efectos de 2do orden."""
    pp = _project()
    esbeltez = read_results_csv(pp, "columnas/esbeltez.csv")
    q_results = read_results_csv(pp, "columnas/q_analysis.csv")
    props = read_csv(pp, "col_props")

    if not esbeltez:
        raise InvalidInput("Sin datos de esbeltez. Ejecute 'cas columna esbeltez' primero.")
    if not props:
        raise InvalidInput("Sin propiedades. Use 'cas columna props ...'.")

    if not q_results:
        q_results = []

    from axis.columnas.analysis import compute_second_order

    results = compute_second_order(esbeltez, props, q_results)

    if not results:
        return "No se pudieron evaluar efectos de segundo orden."

    write_results_csv(pp, "columnas/segundo_orden.csv", results)

    for i, r in enumerate(results):
        r["N"] = str(i + 1)
    cols = [
        "N",
        "Story",
        "Unique_Name",
        "Direction",
        "Arriostrado",
        "k",
        "I",
        "r",
        "lu",
        "M1/M2",
        "34-12(M1/M2)",
        "(k*lu)/r",
        "Ignorar_2do_Orden",
    ]
    return (
        "PASO 3: Efectos de Segundo Orden\n"
        "  Arriostrado: (k*lu)/r <= 34-12*(M1/M2) <= 40\n"
        "  No arriostrado: (k*lu)/r < 22\n\n"
        + format_table(results, columns=cols)
        + "\n\nResultados guardados en results/columnas/segundo_orden.csv"
    )
