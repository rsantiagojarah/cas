"""Texto de predimensionamiento; el informe de diseño usa solo las tablas originales."""

from axis.reportes.plate_records import rounded as n


def preliminary(report, data):
    report.section("PREDIMENSIONAMIENTO DE ACERO EN NÚCLEOS")
    report.paragraph("  Propuesta inicial para dibujar el refuerzo; no sustituye la verificación de la sección final.")
    report.table(["Placa", "Piso", "Dir.", "Mu Tn·m", "H m", "As cm²", "Barras por núcleo"],
                 [[r["pier"], r["Story"], r["axis"], n(r["Mu"]), n(r["H_total"]), n(r["As"]),
                   f"{r['bars_per_core']} de {r['diameter_mm']:g} mm"] for r in data.get("preliminary", {}).get("rows", [])])
    for error in data.get("preliminary", {}).get("errors", []):
        report.paragraph(f"  {error['pier']}: {error['error']}")
