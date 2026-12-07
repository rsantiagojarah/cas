"""Presentacion compartida de espectro, cortante minimo y reparto de fuerzas."""

from __future__ import annotations

from typing import Optional, Any
import pandas as pd

from axis.presentation.tables import format_table
from axis.presentation.colors import heading, arrow, ok, fail, table_label, dim, bold
from axis.sismico.cortante_minima import DECIMALES_CORTANTE_TN
from axis.sismico.tables_e030_2026 import TABLA_CLASIFICACION


def _ascii_plot_sa(filas_espectro: list[dict]) -> str:
    """Grafico CLI del espectro Sa vs T tipo plot ASCII (estilo plotext con '*')."""
    if not filas_espectro:
        return dim("(sin datos para grafico)")
    # Extraer T y Sa
    ts: list[float] = []
    sas: list[float] = []
    for fila in filas_espectro:
        try:
            t = float(fila.get("T", 0.0))
            sa = float(fila.get("Sa", 0.0))
        except (TypeError, ValueError):
            continue
        ts.append(t)
        sas.append(sa)
    if not ts or not sas:
        return dim("(sin datos numericos para grafico)")
    t_min, t_max = min(ts), max(ts)
    sa_min, sa_max = 0.0, max(sas)
    if t_max <= t_min:
        t_max = t_min + 1.0
    if sa_max <= sa_min:
        sa_max = sa_min + 1.0
    # Tamaño del grafico (ancho x alto en celdas) – mayor resolución
    width, height = 60, 10
    grid = [[" " for _ in range(width)] for _ in range(height)]
    # Mapear puntos Sa(T) a la grilla usando '*'
    for t, sa in zip(ts, sas):
        x = int((t - t_min) / (t_max - t_min) * (width - 1))
        x = max(0, min(width - 1, x))
        frac_y = (sa - sa_min) / (sa_max - sa_min) if sa_max > sa_min else 0.0
        y = height - 1 - int(round(frac_y * (height - 1)))
        y = max(0, min(height - 1, y))
        grid[y][x] = "*"
    # Construir lineas con etiquetas Sa a la izquierda
    label_width = 6
    lines: list[str] = [bold("Sa (m/s²)\n")]
    for row in range(height):
        # Etiquetas Sa(m/s²) tipo 1.0, 0.8, 0.6, ...
        nivel = sa_max * (height - 1 - row) / (height - 1)
        label = f"{nivel:4.3g}".rjust(label_width - 1) + " "
        lines.append(f"{label}|{''.join(grid[row])}")
    # Eje T en la base
    axis = " " * label_width + "+" + "-" * width
    lines.append(axis)
    # Marcas de T(s) aproximadas (5 marcas equiespaciadas)
    ratios = [0.0, 0.25, 0.5, 0.75, 1.0]
    tick_vals = [t_min + (t_max - t_min) * r for r in ratios]
    tick_line = [" " for _ in range(width)]
    for r, val in zip(ratios, tick_vals):
        txt = f"{val:.2f}"
        pos = int(r * (width - 1))
        pos = max(0, min(width - len(txt), pos))
        for i, ch in enumerate(txt):
            tick_line[pos + i] = ch
    lines.append(" " * (label_width + 1) + "".join(tick_line) + "  T (s)")
    return "\n".join(lines)


def paso13_espectro(
    z: float,
    u: float,
    s_val: float,
    r: float,
    filas_espectro: list[dict],
) -> str:
    """Paso 13: Espectro Sa vs T mostrado como grafico CLI (no tabla)."""
    salida = heading("13 - Espectro sismico Sa\n")
    salida += dim("Sa = (Z * U * C * S / R) * g\n")
    salida += table_label("Grafico CLI - Espectro Sa vs T:\n")
    salida += _ascii_plot_sa(filas_espectro)
    return salida


def paso14_cortante_minima(
    sentido: str,
    datos_cortante: Optional[dict[str, Any]],
    tabla_etabs: Optional[pd.DataFrame],
) -> str:
    """Paso 14: Verificación cortante mínima (salida resumida)."""
    salida = heading(f"14 - Verificacion cortante minima (sentido {sentido})\n")
    if not datos_cortante or datos_cortante.get("estado") == "sin_verificar":
        motivo = (datos_cortante or {}).get("motivo", "Sin resultados basales disponibles.")
        salida += "\nNo se puede verificar cortante minima: " + motivo
        return salida
    estatico = float(datos_cortante.get("cortante_estatico", 0.0))
    dinamico = float(datos_cortante.get("cortante_dinamico", 0.0))
    requiere_escalar = bool(datos_cortante.get("requiere_escalar", False))
    factor_escala = float(datos_cortante.get("factor_escala", 1.0))
    dinamico_esc = float(datos_cortante.get("cortante_dinamico_escalado", dinamico))
    cumple_con = bool(datos_cortante.get("cumple_con_escalar", False))
    tabla_resumen = [
        {"Tipo": "Sismo estatico (Vest)", "Cortante basal (Tn)": round(abs(estatico), 2)},
        {"Tipo": "Sismo dinamico (Vdin)", "Cortante basal (Tn)": round(abs(dinamico), 2)},
    ]
    salida += table_label("Tabla - Cortante en la base:\n")
    salida += format_table(tabla_resumen)

    v_usada = round(abs(dinamico_esc if requiere_escalar else dinamico), DECIMALES_CORTANTE_TN)
    necesita_txt = "Si" if requiere_escalar else "No"
    cumple_txt = ok("Si") if cumple_con else fail("No")
    salida += f"\n{bold('Necesita escalar')}: {necesita_txt}"
    if requiere_escalar:
        salida += f" (gamma = {factor_escala:.3f})"
    salida += f"\n{bold('Cortante a considerar Vbas')}: {v_usada:.2f}\n"
    salida += arrow(f"Cumple cortante minima: {cumple_txt}")
    return salida


def paso15_hipotesis(
    sentido: str,
    cortante_basal: float,
    cortante_columnas: float,
    cortante_muros: float,
    pct_columnas: float,
    pct_muros: float,
    sistema_clasificado: str,
) -> str:
    """Paso 15: Tabla cortante columnas y muros con % respecto a basal."""
    salida = heading(f"15 - Revision hipotesis de analisis (sentido {sentido})\n")
    tabla = [
        {"Elemento": "Cortante basal", "Cortante (Tn)": round(cortante_basal, 2), "% del basal": "100%"},
        {"Elemento": "Columnas", "Cortante (Tn)": round(cortante_columnas, 2), "% del basal": f"{pct_columnas:.1f}%"},
        {"Elemento": "Muros", "Cortante (Tn)": round(cortante_muros, 2), "% del basal": f"{pct_muros:.1f}%"},
    ]
    salida += table_label("Tabla - Cortante columnas y muros (% respecto a basal):\n") + format_table(tabla)
    salida += "\n" + table_label("Clasificacion E.030:\n") + format_table(TABLA_CLASIFICACION)
    salida += "\n" + arrow(f"Sistema clasificado: {bold(sistema_clasificado)}")
    return salida
