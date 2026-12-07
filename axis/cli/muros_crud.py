"""Comandos y cálculos extraídos por responsabilidad; contratos públicos conservados."""

from __future__ import annotations
from axis.cli.muros_common import _MUROS_FIELDS, _project
from axis.core.exceptions import InvalidInput
from axis.cli.tables import format_table
from axis.core.database import read_csv
from axis.core.database import write_csv


def handle_muro_add(args: list[str]) -> str:
    """cas muro add <nombre> <hm> <lm> <t> <fc> <fy> <fyt> <Pu> <Vu> <Mu> [delta_u] [c] [Mn]

    Almacena datos de un muro para diseño posterior.
    Unidades: hm/lm/t en cm, fc/fy/fyt en kg/cm², Pu en Tn, Vu en Tn, Mu en Tn-m
    Opcionales: delta_u en cm, c en cm, Mn en Tn-m
    """
    pp = _project()
    if len(args) < 10:
        raise InvalidInput(
            "Uso: cas muro add <nombre> <hm> <lm> <t> <fc> <fy> <fyt> <Pu> <Vu> <Mu> "
            "[delta_u] [c] [Mn]\n"
            "  Unidades: hm/lm/t(cm) fc/fy/fyt(kg/cm²) Pu(Tn) Vu(Tn) Mu(Tn-m)\n"
            "  Opcionales: delta_u(cm) c(cm) Mn(Tn-m)"
        )
    try:
        nombre = args[0]
        hm = float(args[1])
        lm = float(args[2])
        t = float(args[3])
        fc = float(args[4])
        fy = float(args[5])
        fyt = float(args[6])
        Pu = float(args[7])
        Vu = float(args[8])
        Mu = float(args[9])
        delta_u = float(args[10]) if len(args) > 10 else ""
        c_val = float(args[11]) if len(args) > 11 else ""
        Mn_man = float(args[12]) if len(args) > 12 else ""
    except ValueError:
        raise InvalidInput("Los parámetros numéricos deben ser válidos.")

    if hm <= 0 or lm <= 0 or t <= 0:
        raise InvalidInput("hm, lm y t deben ser positivos.")
    if fc <= 0 or fy <= 0 or fyt <= 0:
        raise InvalidInput("fc, fy y fyt deben ser positivos.")

    row = {
        "nombre": nombre,
        "hm": hm,
        "lm": lm,
        "t": t,
        "fc": fc,
        "fy": fy,
        "fyt": fyt,
        "Pu": Pu,
        "Vu": Vu,
        "Mu": Mu,
        "delta_u": delta_u,
        "c": c_val,
        "Mn_manual": Mn_man,
    }

    existing = read_csv(pp, "muros")
    idx = next((i for i, r in enumerate(existing) if r.get("nombre") == nombre), None)
    if idx is not None:
        existing[idx] = row
        msg = f"Muro '{nombre}' actualizado."
    else:
        existing.append(row)
        msg = f"Muro '{nombre}' agregado."

    write_csv(pp, existing, "muros", _MUROS_FIELDS)

    for i, r in enumerate(existing):
        r["N"] = str(i + 1)
    cols = ["N", "nombre", "hm", "lm", "t", "fc", "fy", "fyt", "Pu", "Vu", "Mu"]
    return msg + "\n\n" + format_table(existing, columns=cols)


def handle_muro_list_data(args: list[str]) -> str:
    """cas muro data  -> Lista muros almacenados para diseño."""
    pp = _project()
    rows = read_csv(pp, "muros")
    if not rows:
        return "No hay muros almacenados. Use 'cas muro add ...' para agregar."
    for i, r in enumerate(rows):
        r["N"] = str(i + 1)
    cols = ["N", "nombre", "hm", "lm", "t", "fc", "fy", "fyt", "Pu", "Vu", "Mu"]
    return "Muros almacenados para diseño\n\n" + format_table(rows, columns=cols)


def handle_muro_delete_data(args: list[str]) -> str:
    """cas muro remove <nombre>  -> Elimina un muro de la lista de datos."""
    pp = _project()
    if not args:
        raise InvalidInput("Uso: cas muro remove <nombre>")
    nombre = args[0]
    rows = read_csv(pp, "muros")
    new_rows = [r for r in rows if r.get("nombre") != nombre]
    if len(new_rows) == len(rows):
        raise InvalidInput(f"No existe muro '{nombre}' en los datos almacenados.")
    write_csv(pp, new_rows, "muros", _MUROS_FIELDS)
    return f"Muro '{nombre}' eliminado de datos."
