"""Handlers irregular: responsabilidad extraída del módulo handlers_irregular."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.cli.irregular_context import CFG_LEGACY, IrregularConfig, _cmd, _config, _extraer_sentido
from axis.cli.irregular_help import _irregular_help
from axis.cli.irregular_mass import _cmd_geometrica_vertical, _cmd_masa
from axis.cli.irregular_plan import _cmd_diafragma, _cmd_esquinas_entrantes
from axis.cli.irregular_records import _cmd_delete, _cmd_list, _cmd_show
from axis.cli.irregular_report import _cmd_report
from axis.cli.irregular_rigidity import _cmd_resistencia, _cmd_rigidez
from axis.cli.irregular_systems import _cmd_discontinuidad, _cmd_sistemas_no_paralelos
from axis.cli.irregular_torsion import _cmd_torsional


def handle_irregular(args: list[str]) -> str:
    """cas irregular <tipo> ... (E.030 legacy)."""
    return dispatch_irregular(args, CFG_LEGACY)


def dispatch_irregular(args: list[str], cfg: IrregularConfig) -> str:
    """
    cas irregular [2026] <tipo> <args...>
    Tipos: torsional, rigidez, resistencia, masa, geometrica-vertical,
           esquinas-entrantes, diafragma, sistemas-no-paralelos, discontinuidad
    """
    token = _config.set(cfg)
    try:
        return _dispatch_irregular_impl(args)
    finally:
        _config.reset(token)


def _dispatch_irregular_impl(args: list[str]) -> str:
    if not args:
        return _irregular_help()
    sub = args[0].lower()
    if sub in ("help", "-h", "--help"):
        return _irregular_help()
    if sub == "list":
        return _cmd_list(args[1:])
    if sub == "show":
        return _cmd_show(args[1:])
    if sub == "delete":
        return _cmd_delete(args[1:])
    if sub == "report":
        return _cmd_report(args[1:])
    if sub == "edit":
        return _cmd_edit(args[1:])
    if sub == "torsional":
        return _cmd_torsional(args[1:])
    if sub in ("rigidez", "piso-blando", "extrema-rigidez"):
        return _cmd_rigidez(args[1:])
    if sub in ("resistencia", "piso-debil", "extrema-resistencia"):
        return _cmd_resistencia(args[1:])
    if sub == "masa":
        return _cmd_masa(args[1:])
    if sub == "geometrica-vertical":
        return _cmd_geometrica_vertical(args[1:])
    if sub == "esquinas-entrantes":
        return _cmd_esquinas_entrantes(args[1:])
    if sub == "diafragma":
        return _cmd_diafragma(args[1:])
    if sub == "sistemas-no-paralelos":
        return _cmd_sistemas_no_paralelos(args[1:])
    if sub in ("discontinuidad", "discontinuidad-extrema"):
        return _cmd_discontinuidad(args[1:])
    raise InvalidInput(f"Tipo desconocido: {sub}. Use: {_cmd()} help")


def _cmd_edit(args: list[str]) -> str:
    if len(args) < 3:
        raise InvalidInput(f"Uso: {_cmd()} edit <id> <tipo> [X|Y] <datos...>")
    aid, tipo, resto = args[0], args[1].lower(), args[2:]
    mapeo = {
        "rigidez": _cmd_rigidez,
        "piso-blando": _cmd_rigidez,
        "extrema-rigidez": _cmd_rigidez,
        "resistencia": _cmd_resistencia,
        "piso-debil": _cmd_resistencia,
        "extrema-resistencia": _cmd_resistencia,
        "torsional": _cmd_torsional,
        "masa": _cmd_masa,
        "geometrica-vertical": _cmd_geometrica_vertical,
    }
    if tipo == "esquinas-entrantes":
        return _cmd_esquinas_entrantes(resto, edit_id=aid)
    if tipo == "diafragma":
        return _cmd_diafragma(resto, edit_id=aid)
    if tipo == "sistemas-no-paralelos":
        return _cmd_sistemas_no_paralelos(resto, edit_id=aid)
    if tipo in ("discontinuidad", "discontinuidad-extrema"):
        return _cmd_discontinuidad(resto, edit_id=aid)
    fn = mapeo.get(tipo)
    if fn:
        sentido, datos_args = _extraer_sentido(resto)
        return fn([sentido] + datos_args, edit_id=aid)
    raise InvalidInput(f"Edicion no soportada para tipo: {tipo}")


from axis.cli.irregular_context import CFG_2026  # public compatibility
