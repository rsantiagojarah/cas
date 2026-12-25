"""Generacion de reportes PDF para analisis estructural."""

__all__ = ["reporte_pdf_sismo"]


def __getattr__(name):
    if name != "reporte_pdf_sismo":
        raise AttributeError(name)
    from axis.reportes.pdf_sismo import reporte_pdf_sismo

    return reporte_pdf_sismo
