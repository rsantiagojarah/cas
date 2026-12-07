"""Comandos y cálculos extraídos por responsabilidad; contratos públicos conservados."""

from __future__ import annotations


def create_wall_docx(
    md_partes: list[str],
    docx_path: str,
    imagenes: list[tuple[str, str]] | None = None,
) -> str | None:
    """Genera el Word (.docx) de muros reutilizando el generador estándar de sismo.

    Usa `generar_docx_sismo` (igual estilo que sismo/irregularidades) y luego
    agrega, si existen, las imágenes de superficie de interacción al final.
    Retorna la ruta si se generó exitosamente, None si no.
    """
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
            for nombre_muro, img in imagenes:
                doc.add_page_break()
                p = doc.add_paragraph()
                run = p.add_run(f"Superficie de interacción – {nombre_muro}")
                run.bold = True
                doc.add_paragraph()
                doc.add_picture(img, width=Cm(15))
            doc.save(ruta)
        except Exception:
            # Si algo falla con las imágenes, dejamos el docx base igual.
            pass

    return ruta
