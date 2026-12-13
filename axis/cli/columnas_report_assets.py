"""Columnas report assets: responsabilidad extraída del módulo handlers_columnas."""

from __future__ import annotations
from pathlib import Path

try:
    import pandas as pd
except ImportError:
    pd = None
from axis.cli.columnas_diagram_data import _columnas_asignadas_a_diagrama, _esfuerzos_para_diagrama, _puntos_superficie_diagrama
from axis.presentation.pm_coordinates import axial_range_caption


def _sanitize_section(name: str) -> str:
    s = name.strip()
    return "".join(c for c in s if c.isalnum() or c in ("-", "_")) or "columna"


def _generar_docx_columnas(
    md_partes: list[str],
    docx_path: str,
    imagenes: list[tuple[str, str]] | None = None,
    report: dict | None = None,
) -> str | None:
    """Genera Word reutilizando el estilo de sismo e inserta imágenes P-M al final."""
    if report is not None:
        try:
            from axis.reportes.column_docx import create_column_docx
        except ImportError:
            return None
        return create_column_docx(report, docx_path, imagenes)
    try:
        from axis.reportes.docx_sismo import generar_docx_sismo
        from docx import Document
        from docx.shared import Cm
    except ImportError:
        return None

    ruta = generar_docx_sismo(md_partes, docx_path)
    if not ruta:
        return None

    if imagenes:
        try:
            doc = Document(ruta)
            for nombre_diag, img in imagenes:
                doc.add_page_break()
                p = doc.add_paragraph()
                run = p.add_run(f"Superficie de interacción – {nombre_diag}")
                run.bold = True
                doc.add_paragraph()
                doc.add_picture(img, width=Cm(15))
            doc.save(ruta)
        except Exception:
            pass

    return ruta


def _imagenes_diagramas_columnas(
    pp: Path,
    esfuerzos_fin: list[dict],
    asignaciones: list[dict],
    diagramas: dict,
    props_unique: set[str],
) -> tuple[list[tuple[str, str]], list[str]]:
    """Una imagen por diagrama, con esfuerzos de columnas asignadas (nominal o último)."""
    from axis.cli.pm_plotter import save_superficie_interaccion

    section_names: set[str] = set()
    for a in asignaciones:
        un = str(a.get("Unique_Name", "")).strip().upper()
        if not un or un not in props_unique:
            continue
        selected = str(a.get("Diagrama_Ultimo") or a.get("Diagrama_Nominal") or "").strip()
        if selected:
            section_names.add(selected)

    imagenes: list[tuple[str, str]] = []
    md_bloques: list[str] = []
    results_dir = pp / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    for section_name in sorted(section_names):
        uns = _columnas_asignadas_a_diagrama(asignaciones, section_name, props_unique)
        puntos = _puntos_superficie_diagrama(diagramas, section_name)
        if not puntos or not uns:
            continue

        puntos_esfuerzo = _esfuerzos_para_diagrama(esfuerzos_fin, uns)
        if not puntos_esfuerzo:
            continue

        tipo_sup = "ultimo" if diagramas.get(f"{section_name}_ultimo") else "nominal"
        from axis.columnas.analysis import InteractionSurface

        surface = InteractionSurface(puntos)
        p_rango = surface.p_bounds()
        img_path = results_dir / f"columnas_reporte_{_sanitize_section(section_name)}_pm.png"
        cols_txt = ", ".join(sorted(uns))
        subtit = f"Sección {section_name} — Resistencia de diseño" if tipo_sup == "ultimo" else f"Sección {section_name} — Resistencia nominal"
        try:
            save_superficie_interaccion(
                puntos,
                str(img_path),
                titulo="Superficie de Interacción P-M2-M3",
                subtitulo=subtit,
                puntos_esfuerzo=puntos_esfuerzo,
                p_rango=p_rango,
            )
            imagenes.append((section_name, str(img_path)))
            md_bloques.append(
                f"## Superficie de interacción – {section_name}\n"
                f"```text\nImagen: {img_path.name}\n"
                f"Columnas: {cols_txt}\n"
                f"Esfuerzos finales verificados: {len(puntos_esfuerzo)}\n```\n"
            )
        except Exception:
            continue

    return imagenes, md_bloques
