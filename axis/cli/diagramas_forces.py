"""Comandos de diagramas de interacción exportados de ETABS."""

from __future__ import annotations
from axis.cli.diagramas_common import _sanitize
from axis.core.exceptions import InvalidInput
from pathlib import Path
import csv
from axis.core.database import read_csv
from axis.core.database import read_results_csv


def read_plot_forces(pp, nombre, section_name, col_un_set, archivo_comb):
    puntos_esfuerzo = None
    # Combinaciones / esfuerzos para graficar puntos sobre la superficie
    if not archivo_comb:
        # 1) Muros: combinaciones ETABS guardadas en muros_multi/<muro>_combinaciones.csv
        comb_path = f"muros_multi/{_sanitize(nombre)}_combinaciones.csv"
        comb_rows = read_results_csv(pp, comb_path)
        if comb_rows:
            puntos_esfuerzo = [{"P": float(r.get("P", 0)), "M2": float(r.get("M2", 0)), "M3": float(r.get("M3", 0))} for r in comb_rows]
        else:
            # 2) Columnas: esfuerzos finales amplificados
            try:
                esf_fin = read_results_csv(pp, "columnas/esfuerzos_finales.csv")
                col_asig = read_csv(pp, "col_asignaciones")
            except Exception:
                esf_fin, col_asig = [], []
            if esf_fin and col_asig:
                # a) Si se pasó un Unique_Name de columna (col_un_set definido), usar solo esa columna
                if col_un_set:
                    un_cols = col_un_set
                else:
                    # b) Si se pasó una sección, usar todas las columnas que tengan asignado este diagrama
                    un_cols = {
                        (a.get("Unique_Name") or "").strip()
                        for a in col_asig
                        if (a.get("Diagrama_Ultimo") or a.get("Diagrama_Nominal") or "").strip() == section_name
                    }
                if un_cols:
                    puntos_esfuerzo = [
                        {
                            "P": float(r.get("P", 0)),
                            "M2": float(r.get("M2", 0)),
                            "M3": float(r.get("M3", 0)),
                        }
                        for r in esf_fin
                        if (r.get("Unique_Name") or "").strip() in un_cols
                    ] or None
    if archivo_comb:
        path_comb = Path(archivo_comb)
        if not path_comb.is_absolute():
            path_comb = Path.cwd() / path_comb
        if not path_comb.exists():
            raise InvalidInput(f"Archivo de combinaciones no encontrado: {path_comb}")
        suf = path_comb.suffix.lower()
        if suf in (".xlsx", ".xls"):
            try:
                import pandas as pd

                df = pd.read_excel(path_comb)
                col_p = "P" if "P" in df.columns else "p"
                col_m2 = "M2" if "M2" in df.columns else "m2"
                col_m3 = "M3" if "M3" in df.columns else "m3"
                puntos_esfuerzo = []
                for _, row in df.iterrows():
                    p_val = row.get(col_p, 0)
                    m2_val = row.get(col_m2, 0)
                    m3_val = row.get(col_m3, 0)
                    if pd.isna(p_val) and pd.isna(m2_val):
                        continue
                    puntos_esfuerzo.append(
                        {
                            "P": float(p_val if not pd.isna(p_val) else 0),
                            "M2": float(m2_val if not pd.isna(m2_val) else 0),
                            "M3": float(m3_val if not pd.isna(m3_val) else 0),
                        }
                    )
            except Exception as e:
                raise InvalidInput(f"No se pudo leer combinaciones desde Excel: {e}") from e
        else:
            with open(path_comb, newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                puntos_esfuerzo = []
                for row in reader:
                    puntos_esfuerzo.append(
                        {
                            "P": float(row["P"] if "P" in row else row["p"]),
                            "M2": float(row["M2"] if "M2" in row else row["m2"]),
                            "M3": float(row["M3"] if "M3" in row else row["m3"]),
                        }
                    )
        if not puntos_esfuerzo:
            raise InvalidInput("El archivo de combinaciones no tiene filas válidas (P, M2, M3).")

    if puntos_esfuerzo:
        from axis.muros.coordinates import assignment_transform, transform_demand

        assignments = read_csv(pp, "muro_asignaciones")
        assignment = next((a for a in assignments if a.get("muro") == nombre), None)
        if assignment is not None:
            try:
                reference = assignment_transform(assignment)
                for row in puntos_esfuerzo:
                    row["P"], row["M2"], row["M3"] = transform_demand(row["P"], row["M2"], row["M3"], **reference)
            except ValueError as exc:
                raise InvalidInput(str(exc)) from exc
    return puntos_esfuerzo
