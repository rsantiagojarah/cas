"""Composición del CLI con funcionalidades opcionales cargadas bajo demanda."""

from __future__ import annotations
import sys
from axis.bootstrap import build_commands
from axis.cli.router import dispatch
from axis.core.exceptions import ProjectNotFound, NoActiveProject, OperationNotRegistered, InvalidInput

HANDLERS = build_commands()


def parse_and_execute(argv: list[str]) -> str:
    return dispatch(argv[1:] if len(argv) > 1 else [], HANDLERS)


def main() -> int:
    try:
        if len(sys.argv) == 1:
            from axis.cli.repl import run_repl

            run_repl(parse_and_execute)
            return 0
        if len(sys.argv) == 2 and sys.argv[1].lower() in ("-h", "--help"):
            from axis.cli.help_text import get_help_text

            print(get_help_text())
            return 0
        if len(sys.argv) == 2 and sys.argv[1].strip() in ("/", "／"):
            from axis.cli.repl import get_slash_commands_text

            print(get_slash_commands_text(), flush=True)
            return 0
        print(parse_and_execute(sys.argv))
        return 0
    except (ProjectNotFound, NoActiveProject, OperationNotRegistered, InvalidInput) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Error inesperado: {exc}", file=sys.stderr)
        return 1
