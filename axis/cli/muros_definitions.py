"""Comandos y cálculos extraídos por responsabilidad; contratos públicos conservados."""

from __future__ import annotations
from axis.cli.muros_common import _DEF_FIELDS, _PISOS_FIELDS, _project
from axis.core.exceptions import InvalidInput
from axis.cli.tables import format_table
from axis.core.database import read_csv
from axis.core.database import write_csv


def handle_muro_def(args: list[str]) -> str:
    """cas muro def <nombre> <lm> <t> <fc> <fy> <fyt>

    Define geometria y materiales de un muro para diseno multipiso.
    Unidades: lm/t(cm), fc/fy/fyt(kg/cm2).
    """
    pp = _project()
    if len(args) < 6:
        raise InvalidInput("Uso: cas muro def <nombre> <lm> <t> <fc> <fy> <fyt>\n" "  lm/t en cm, fc/fy/fyt en kg/cm2")
    try:
        nombre = args[0]
        lm = float(args[1])
        t_val = float(args[2])
        fc = float(args[3])
        fy = float(args[4])
        fyt = float(args[5])
    except ValueError:
        raise InvalidInput("Parametros numericos invalidos.")
    if lm <= 0 or t_val <= 0 or fc <= 0 or fy <= 0 or fyt <= 0:
        raise InvalidInput("Todos los valores deben ser positivos.")

    row = {"nombre": nombre, "lm": lm, "t": t_val, "fc": fc, "fy": fy, "fyt": fyt}
    existing = read_csv(pp, "muros_def")
    idx = next((i for i, r in enumerate(existing) if r.get("nombre") == nombre), None)
    if idx is not None:
        existing[idx] = row
        msg = f"Muro '{nombre}' actualizado."
    else:
        existing.append(row)
        msg = f"Muro '{nombre}' definido."
    write_csv(pp, existing, "muros_def", _DEF_FIELDS)
    for i, r in enumerate(existing):
        r["N"] = str(i + 1)
    return msg + "\n\n" + format_table(existing, columns=["N"] + _DEF_FIELDS)


def handle_muro_piso(args: list[str]) -> str:
    """cas muro piso <nombre_muro> <N_piso> <hm> <Pu> <Vu> <Mu> [Mn] [c]

    Agrega un piso al muro. Unidades: hm(cm), Pu(Tn), Vu(Tn), Mu(Tn-m), Mn(Tn-m), c(cm).
    """
    pp = _project()
    if len(args) < 6:
        raise InvalidInput(
            "Uso: cas muro piso <nombre_muro> <N_piso> <hm> <Pu> <Vu> <Mu> [Mn] [c]\n" "  hm(cm), Pu(Tn), Vu(Tn), Mu(Tn-m), Mn(Tn-m), c(cm)"
        )
    try:
        muro = args[0]
        piso = int(args[1])
        hm = float(args[2])
        Pu = float(args[3])
        Vu = float(args[4])
        Mu = float(args[5])
        Mn = float(args[6]) if len(args) > 6 else ""
        c_v = float(args[7]) if len(args) > 7 else ""
    except ValueError:
        raise InvalidInput("Parametros numericos invalidos.")

    defs = read_csv(pp, "muros_def")
    if not any(r.get("nombre") == muro for r in defs):
        raise InvalidInput(f"Muro '{muro}' no definido. Use 'cas muro def {muro} ...' primero.")

    row = {"muro": muro, "piso": piso, "hm": hm, "Pu": Pu, "Vu": Vu, "Mu": Mu, "Mn_manual": Mn, "c": c_v}

    existing = read_csv(pp, "muros_pisos")
    idx = next((i for i, r in enumerate(existing) if r.get("muro") == muro and str(r.get("piso")) == str(piso)), None)
    if idx is not None:
        existing[idx] = row
        msg = f"Piso {piso} de '{muro}' actualizado."
    else:
        existing.append(row)
        msg = f"Piso {piso} agregado a '{muro}'."
    write_csv(pp, existing, "muros_pisos", _PISOS_FIELDS)

    pisos_muro = [r for r in existing if r.get("muro") == muro]
    for i, r in enumerate(pisos_muro):
        r["N"] = str(i + 1)
    cols = ["N", "muro", "piso", "hm", "Pu", "Vu", "Mu", "Mn_manual", "c"]
    return msg + "\n\n" + format_table(pisos_muro, columns=cols)


def handle_muro_pisos(args: list[str]) -> str:
    """cas muro pisos [nombre]  -> Lista pisos de un muro (o todos)."""
    pp = _project()
    rows = read_csv(pp, "muros_pisos")
    if not rows:
        return "No hay pisos definidos. Use 'cas muro piso ...' para agregar."
    nombre = args[0] if args else None
    if nombre:
        rows = [r for r in rows if r.get("muro") == nombre]
        if not rows:
            raise InvalidInput(f"Sin pisos para muro '{nombre}'.")
    for i, r in enumerate(rows):
        r["N"] = str(i + 1)
    cols = ["N", "muro", "piso", "hm", "Pu", "Vu", "Mu", "Mn_manual", "c"]
    return "Pisos definidos\n\n" + format_table(rows, columns=cols)


def handle_muro_del_piso(args: list[str]) -> str:
    """cas muro del-piso <nombre> <N_piso>  -> Elimina un piso."""
    pp = _project()
    if len(args) < 2:
        raise InvalidInput("Uso: cas muro del-piso <nombre> <N_piso>")
    muro = args[0]
    piso = args[1]
    rows = read_csv(pp, "muros_pisos")
    new = [r for r in rows if not (r.get("muro") == muro and str(r.get("piso")) == piso)]
    if len(new) == len(rows):
        raise InvalidInput(f"No existe piso {piso} de muro '{muro}'.")
    write_csv(pp, new, "muros_pisos", _PISOS_FIELDS)
    return f"Piso {piso} de '{muro}' eliminado."
