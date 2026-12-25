"""Inercia long term: responsabilidad extraída del módulo handlers_inercia."""

from __future__ import annotations
from axis.core.exceptions import NoActiveProject, InvalidInput
from axis.core.project import get_active_project_path
from axis.core.database import read_csv
from axis.core.utils import to_float
from axis.cli.handlers import get_base_path

XI_TIEMPO = {"3meses": 1.0, "6meses": 1.2, "12meses": 1.4, "5anos": 2.0}


FLUJO_LAMBDA = """
Factor deflexión diferida (λΔ): λΔ = ξ / (1 + 50·ρ')
  ρ' = As'/(b·d)  cuantía acero compresión (en centro del tramo o en apoyo para voladizo).
  ξ: 3meses=1.0, 6meses=1.2, 12meses=1.4, 5anos o más=2.0.
  Deflexión adicional a largo plazo = λΔ × deflexión inmediata (carga sostenida).

"""


def _parse_xi(val: str) -> float:
    """Convierte 3meses|6meses|12meses|5anos o número a ξ."""
    v = val.strip().lower()
    if v in XI_TIEMPO:
        return XI_TIEMPO[v]
    try:
        x = to_float(val)
        if x in (1.0, 1.2, 1.4, 2.0):
            return x
    except (InvalidInput, ValueError):
        pass
    raise InvalidInput("xi debe ser: 3meses, 6meses, 12meses, 5anos o 1.0, 1.2, 1.4, 2.0")


def handle_ie_lambda(args: list[str]) -> str:
    """cas inercia lambda <b> <d> <As'> <xi>  o  cas inercia lambda <elemento> <xi>"""
    if len(args) == 4:
        b = to_float(args[0])
        d = to_float(args[1])
        as_p = to_float(args[2], 0)
        xi = _parse_xi(args[3])
        b_d = b * d
        rho_p = as_p / b_d if b_d > 0 else 0.0
        lambda_D = xi / (1.0 + 50.0 * rho_p)
        return (
            FLUJO_LAMBDA
            + f"b={b} cm, d={d} cm, As'={as_p} cm², ξ={xi}\n"
            + f"ρ' = {rho_p:.6f}\n"
            + f"λΔ = {lambda_D:.4f}\n"
            + "Deflexión adicional = λΔ × deflexión inmediata (carga sostenida)."
        )
    if len(args) == 2:
        project_path = get_active_project_path(get_base_path())
        if not project_path:
            raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
        elemento, xi_val = args[0], args[1]
        xi = _parse_xi(xi_val)
        elementos = read_csv(project_path, "ie_elementos")
        elem = next((e for e in elementos if e.get("nombre") == elemento), None)
        if not elem or not all(elem.get(k) for k in ("b", "d")):
            raise InvalidInput(f"Elemento '{elemento}' no existe o no tiene b, d. Use: cas inercia list.")
        caso = elem.get("caso", "")
        sec_rho = "apoyo" if caso == "voladizo" else "centro"
        secciones = read_csv(project_path, "ie_secciones")
        s = next((s for s in secciones if s.get("elemento") == elemento and s.get("seccion") == sec_rho), None)
        if not s:
            raise InvalidInput(f"Falta sección '{sec_rho}' para elemento '{elemento}'.")
        b = to_float(elem["b"])
        d = to_float(elem["d"])
        as_p = to_float(s.get("as_compresion"), 0)
        b_d = b * d
        rho_p = as_p / b_d if b_d > 0 else 0.0
        lambda_D = xi / (1.0 + 50.0 * rho_p)
        return (
            FLUJO_LAMBDA
            + f"Elemento: {elemento}, ξ={xi}, sección para ρ': {sec_rho}\n"
            + f"b={b} cm, d={d} cm, As'={as_p} cm²\n"
            + f"ρ' = {rho_p:.6f}\n"
            + f"λΔ = {lambda_D:.4f}\n"
            + "Deflexión adicional = λΔ × deflexión inmediata (carga sostenida)."
        )
    raise InvalidInput("Uso: cas lambda <b> <d> <As'> <xi>  o  cas lambda <elemento> <xi>\n" "  xi: 3meses|6meses|12meses|5anos")
