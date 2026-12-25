"""Sismo factors 2026: responsabilidad extraída del módulo sismo_handlers_2026."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.cli.tables import format_table
from axis.cli.colors import heading
from axis.sismico.irregularidades_e030_2026 import calcular_factores_irregularidad, tabla_codigos_altura, tabla_codigos_planta
from axis.cli.sismo_text_2026 import _resumen_factores


def handle_sismo_irregularidades(args: list[str]) -> str:
    """
    Comandos:
      cas sismo irregularidades
      cas sismo irregularidades calcular <cod_altura> <cod_planta>
    """
    if not args:
        salidas = [
            heading("Irregularidades E.030 - Codigos CLI"),
            "",
            "Altura (Ia):",
            format_table(tabla_codigos_altura()),
            "",
            "Planta (Ip):",
            format_table(tabla_codigos_planta()),
            "",
            "Uso:",
            "  cas sismo irregularidades calcular <cod_altura> <cod_planta>",
            "  <cod_...> = codigos separados por coma; use '-' o 'ninguna' si no aplica.",
            "Ejemplo:",
            "  cas sismo irregularidades calcular rb,masa tors",
        ]
        return "\n".join(salidas)
    sub = args[0].lower()
    if sub in ("help", "-h", "--help"):
        return handle_sismo_irregularidades([])
    if sub in ("calcular", "calc"):
        if len(args) < 3:
            raise InvalidInput("Uso: cas sismo irregularidades calcular <cod_altura> <cod_planta>")
        try:
            factores = calcular_factores_irregularidad(args[1], args[2])
        except ValueError as e:
            raise InvalidInput(str(e))
        salida = _resumen_factores(factores)
        if factores.get("tiene_extrema"):
            salida += "\n\nADVERTENCIA: Se detecto al menos una irregularidad extrema."
        return salida
    raise InvalidInput("Subcomando desconocido en irregularidades. Use: calcular")
