"""Help text: responsabilidad extraída del módulo help_text."""

from __future__ import annotations
from axis.cli.help_catalog import HELP_MAP
from axis.cli.help_overview import HELP_LINES


def get_help_text(topic: str | None = None) -> str:
    """Texto de ayuda general o por comando."""
    if topic:
        t = topic.lower()
        if t in HELP_MAP:
            return HELP_MAP[t]
        return f"Comando desconocido: {topic}\n\nComandos: {', '.join(HELP_MAP)}"
    return "\n".join(HELP_LINES)
