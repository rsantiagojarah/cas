"""Comandos y cálculos extraídos por responsabilidad; contratos públicos conservados."""

from __future__ import annotations
from axis.cli.muros_common import _project
from axis.core.exceptions import InvalidInput
from axis.core.database import ensure_data_csv_exists
from axis.cli.tables import format_table
from axis.core.database import read_csv
from axis.core.database import read_json
from axis.core.database import write_csv


def handle_muro_asignar(args: list[str]) -> str:
    """cas muro asignar <nombre_muro> <Diagrama_Nominal> [Diagrama_Ultimo] [EJES giro d2_m d3_m]

    Asigna diagramas de interacción a un muro. El muro debe existir en muros_def.
    """
    pp = _project()
    if len(args) < 2:
        raise InvalidInput(
            "Uso: cas muro asignar <nombre_muro> <Diagrama_Nominal> [Diagrama_Ultimo] [EJES giro d2_m d3_m]\n"
            "  nombre_muro: mismo que en 'cas muro def'\n"
            "  Diagrama_Nominal: nombre de sección con diagrama nominal cargado\n"
            "  Diagrama_Ultimo: opcional; si se omite se usa el nominal"
        )
    nombre_muro = args[0].strip()
    nom = args[1].strip()
    ult = args[2].strip() if len(args) > 2 and args[2].upper() != "EJES" else nom
    transform = {}
    if "EJES" in [a.upper() for a in args]:
        index = [a.upper() for a in args].index("EJES")
        if len(args) != index + 4:
            raise InvalidInput("EJES requiere giro_deg origen2_m origen3_m; use 0 0 0 si coinciden.")
        try:
            rotation, d2, d3 = map(float, args[index + 1 :])
        except ValueError as exc:
            raise InvalidInput("La transformación EJES debe ser numérica.") from exc
        import math

        if not all(math.isfinite(v) for v in (rotation, d2, d3)):
            raise InvalidInput("La transformación EJES debe ser finita.")
        transform = {"EjesConfirmados": True, "Giro": rotation, "Origen2": d2, "Origen3": d3}

    defs = read_csv(pp, "muros_def")
    if not any(r.get("nombre") == nombre_muro for r in defs):
        raise InvalidInput(f"Muro '{nombre_muro}' no definido. Use 'cas muro def ...' primero.")

    diagramas = read_json(pp, "diagramas.json") or {}
    if f"{nom}_nominal" not in diagramas:
        raise InvalidInput(f"No existe diagrama con nombre '{nom}'. Use 'cas diagrama list' para ver secciones disponibles.")
    if f"{ult}_ultimo" not in diagramas:
        raise InvalidInput(f"No existe diagrama con nombre '{ult}'.")

    fieldnames = ["muro", "Diagrama_Nominal", "Diagrama_Ultimo", "EjesConfirmados", "Giro", "Origen2", "Origen3"]
    ensure_data_csv_exists(pp, "muro_asignaciones", fieldnames)
    existing = read_csv(pp, "muro_asignaciones")
    idx = next((i for i, r in enumerate(existing) if r.get("muro") == nombre_muro), None)
    row = {"muro": nombre_muro, "Diagrama_Nominal": nom, "Diagrama_Ultimo": ult, **transform}
    if idx is not None:
        existing[idx] = row
        msg = f"Asignación del muro '{nombre_muro}' actualizada."
    else:
        existing.append(row)
        msg = f"Asignación del muro '{nombre_muro}' creada."

    write_csv(pp, existing, "muro_asignaciones", fieldnames)

    rows_fmt = [{"N": i + 1, **r} for i, r in enumerate(existing)]
    if not transform:
        msg += " Ejes/origen pendientes: use EJES giro_deg d2_m d3_m para habilitar la verificación."
    return msg + "\n\n" + format_table(rows_fmt, columns=["N", "muro", "Diagrama_Nominal", "Diagrama_Ultimo"])
