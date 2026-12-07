"""Columnas summary: responsabilidad extraída del módulo columnas_report."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.core.database import read_csv, read_results_csv, write_results_csv
from axis.cli.tables import format_table
from axis.cli.columnas_common import _project


def handle_columna_resumen(args: list[str]) -> str:
    """cas columna resumen -> Resumen de verificacion P-M. Solo columnas con propiedades."""
    pp = _project()
    verificacion = read_results_csv(pp, "columnas/verificacion_pm.csv")
    props = read_csv(pp, "col_props")

    if not verificacion:
        raise InvalidInput("Sin resultados de verificacion. Ejecute 'cas columna verificacion'.")
    if not props:
        raise InvalidInput("Sin propiedades. Use 'cas columna props ...'.")

    props_unique = {str(r.get("Unique_Name", "")).strip() for r in props}
    verificacion = [r for r in verificacion if str(r.get("Unique_Name", "")).strip() in props_unique]
    from axis.columnas.analysis import compute_pm_summary

    results = compute_pm_summary(verificacion)

    if not results:
        return "No se pudo generar resumen."

    write_results_csv(pp, "columnas/resumen_pm.csv", results)

    for i, r in enumerate(results):
        r["N"] = str(i + 1)
    cols = ["N", "Story", "Unique_Name", "Ratio_Max", "Cumple"]

    n_ok = sum(1 for r in results if r.get("Cumple") == "Si")
    n_total = len(results)

    return (
        "RESUMEN: Verificacion P-M por Columna\n\n"
        + format_table(results, columns=cols)
        + f"\n\n  {n_ok}/{n_total} columnas cumplen verificacion P-M."
        + "\n\nResultados guardados en results/columnas/resumen_pm.csv"
    )
