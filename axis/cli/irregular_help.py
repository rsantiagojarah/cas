"""Irregular help: responsabilidad extraída del módulo handlers_irregular."""

from __future__ import annotations
from axis.cli.colors import heading, dim
from axis.cli.irregular_context import CFG_2026, _cmd, _current_config


def _irregular_help() -> str:
    ta, tp = _current_config().tabla_altura, _current_config().tabla_planta
    p = _cmd()
    return (
        heading(f"Verificacion de irregularidades {_current_config().norma_label} ({ta} y {tp})\n")
        + dim("Datos manuales o importar desde ETABS. Requiere proyecto activo. Analisis por sentido X e Y.\n\n")
        + f"Todos los comandos: {p} <tipo> <X|Y> <datos...>  (sentido obligatorio salvo tipos de planta indicados)\n\n"
        + f"Persistencia: {p} list | show [id] | delete <id> | edit <id> <tipo> X|Y datos... | report [nombre]\n\n"
        + f"Planta ({tp}):\n"
        + f"  {p} torsional X|Y no-aplica | u_a1 u_b1 u_a2 u_b2 ...\n"
        + f"  {p} esquinas-entrantes no-aplica | ea1 eb1 ta1 tb1 ...\n"
        + f"  {p} diafragma no-aplica | ab1 br1 sn1 st1 ab2 br2 sn2 st2 ...\n"
        + f"  {p} sistemas-no-paralelos no-aplica | angulo\n\n"
        + f"Altura ({ta}):\n"
        + f"  {p} rigidez X|Y no-aplica | etabs | k1 k2 k3 ... kn\n"
        + f"  {p} resistencia X|Y no-aplica | etabs | V1 V2 V3 ... Vn\n"
        + ("    ETABS compara areas por material (preliminar, sin Ia). V1...Vn son capacidades desde la base.\n"
           if _current_config() is CFG_2026 else "")
        + f"  {p} masa X|Y [sotano|no-sotano] no-aplica | etabs | P1 P2 ...\n"
        + f"  {p} geometrica-vertical X|Y no-aplica | D1 D2 D3 ... Dn\n"
        + f"  {p} discontinuidad no-aplica | L1 d1 L2 d2 ...\n\n"
        + f"Ej: {p} rigidez X 500 800 750 | {p} list"
        + (
            dim(
                f"\n\nTras verificar, use: cas sismo 2026 irregularidades calcular <cod_alt> <cod_planta>\n"
                f"  o: cas sismo 2026 rapido <sentido> Z U perfil R Material <cod_alt> <cod_planta>\n"
            )
            if _current_config() is CFG_2026
            else ""
        )
    )
