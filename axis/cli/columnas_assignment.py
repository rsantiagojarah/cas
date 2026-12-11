"""Columnas assignment: responsabilidad extraída del módulo handlers_columnas."""

from __future__ import annotations
from pathlib import Path
from axis.core.exceptions import InvalidInput
from axis.core.database import read_csv, write_csv, ELEMENT_FIELDNAMES
from axis.cli.tables import format_table
from axis.cli.columnas_common import _project


def _expand_un_tokens(tokens: list[str]) -> list[str]:
    """Separa nombres unidos por comas (ej. '12,24,16' -> ['12','24','16'])."""
    out: list[str] = []
    for t in tokens:
        for part in str(t).replace(";", ",").split(","):
            p = part.strip()
            if p:
                out.append(p)
    return out


def _unique_names_from_esfuerzos(pp: Path, only_missing: bool = False) -> list[str]:
    """Unique_Name distintos en col_esfuerzos; opcionalmente solo sin asignar."""
    esfuerzos = read_csv(pp, "col_esfuerzos")
    seen: set[str] = set()
    names: list[str] = []
    for r in esfuerzos:
        un = str(r.get("Unique_Name", "")).strip()
        if not un or un in seen:
            continue
        seen.add(un)
        names.append(un)
    if only_missing:
        asig = {str(r.get("Unique_Name", "")).strip() for r in read_csv(pp, "col_asignaciones")}
        names = [n for n in names if n not in asig]
    return sorted(names)


def _upsert_col_asignacion(
    existing: list[dict],
    un: str,
    nom: str,
    ult: str,
) -> str:
    """Inserta o actualiza asignación. Retorna 'agregadas' o 'actualizadas'."""
    row = {"Unique_Name": un, "Diagrama_Nominal": nom, "Diagrama_Ultimo": ult}
    idx = next(
        (i for i, r in enumerate(existing) if r.get("Unique_Name") == un),
        None,
    )
    if idx is not None:
        existing[idx] = row
        return "actualizadas"
    existing.append(row)
    return "agregadas"


def _parse_asignar_bulk_diagramas(rest: list[str]) -> tuple[list[str], str, str]:
    """Parsea lista de UN y nombres de diagrama (con o sin separador '--')."""
    if not rest:
        raise InvalidInput("Faltan nombres de diagrama (Nominal y opcional Ultimo).")
    if "--" in rest:
        sep = rest.index("--")
        un_tokens = _expand_un_tokens(rest[:sep])
        diag = [t.strip() for t in rest[sep + 1 :] if t.strip()]
    elif len(rest) == 2:
        un_tokens = _expand_un_tokens([rest[0]])
        diag = [rest[1].strip()]
    elif len(rest) >= 3:
        # Sin '--': el ultimo token es Nominal; el resto son Unique_Name.
        # Nominal + Ultimo: use '--' (ej. asignar-bulk 12 24 -- Col30 Col30u).
        un_tokens = _expand_un_tokens(rest[:-1])
        diag = [rest[-1].strip()]
    else:
        raise InvalidInput("Pocos argumentos. Use: <UN...> <Nom> o <UN...> -- <Nom> [Ult].")
    if not un_tokens:
        raise InvalidInput("Indique al menos un Unique_Name.")
    if not diag:
        raise InvalidInput("Indique Diagrama_Nominal (y opcional Diagrama_Ultimo).")
    nom = diag[0]
    ult = diag[1] if len(diag) > 1 else nom
    return un_tokens, nom, ult


def _format_asignaciones_table(existing: list[dict]) -> str:
    for i, r in enumerate(existing):
        r["N"] = str(i + 1)
    cols = ["N", "Unique_Name", "Diagrama_Nominal", "Diagrama_Ultimo"]
    return format_table(existing, columns=cols)


def handle_columna_asignar(args: list[str]) -> str:
    """cas columna asignar <Unique_Name> <Diagrama_Nominal> [Diagrama_Ultimo]"""
    pp = _project()
    if len(args) < 2:
        raise InvalidInput(
            "Uso: cas columna asignar <Unique_Name> <Diagrama_Nominal> [Diagrama_Ultimo]\n"
            "  Varias columnas: cas columna asignar-bulk <UN1> <UN2> ... <Nom> [Ult]"
        )
    from axis.cli.columnas_axes import split_axes
    from axis.application.column_assignments import assign_diagrams

    args, axes = split_axes(args)
    if len(args) not in (2, 3):
        raise InvalidInput("Uso: columna asignar UN Nominal [Ultimo] [EJES giro d2_m d3_m]")
    try:
        assign_diagrams(pp, [args[0]], args[1], args[2] if len(args) == 3 else args[1], axes)
    except (ValueError, TypeError, OSError) as exc:
        raise InvalidInput(str(exc)) from exc
    return "Asignación guardada." + (" Ejes/origen pendientes." if axes is None else "")


def handle_columna_asignar_bulk(args: list[str]) -> str:
    """cas columna asignar-bulk: mismo diagrama P-M para varias columnas."""
    pp = _project()
    if not args:
        raise InvalidInput(
            "Uso habitual:\n"
            "  cas columna asignar-bulk <UN1> <UN2> ... <Nominal> [Ultimo]\n"
            "  cas columna asignar-bulk <UN1> <UN2> ... -- <Nominal> [Ultimo]\n"
            "\n"
            "Ejemplos:\n"
            "  cas columna asignar-bulk 12 24 16 Col30x50\n"
            "  cas columna asignar-bulk 12 24 16 -- Col30x50 Col30x50_ult\n"
            "  cas columna asignar-bulk 12,24,16 Col30x50\n"
            "\n"
            "Atajos (mismo diagrama para muchas columnas sin listarlas):\n"
            "  cas columna asignar-bulk --todas <Nominal> [Ultimo]\n"
            "  cas columna asignar-bulk --faltantes <Nominal> [Ultimo]"
        )

    from axis.cli.columnas_axes import split_axes
    from axis.application.column_assignments import assign_diagrams

    args, axes = split_axes(args)
    if args[0] in ("--todas", "--faltantes"):
        if len(args) not in (2, 3):
            raise InvalidInput("Tras --todas/--faltantes indique Nominal [Ultimo].")
        names = _unique_names_from_esfuerzos(pp, only_missing=args[0] == "--faltantes")
        nominal, ultimate = args[1], args[2] if len(args) == 3 else args[1]
    else:
        names, nominal, ultimate = _parse_asignar_bulk_diagramas(args)
    try:
        count = assign_diagrams(pp, names, nominal, ultimate, axes)
    except (ValueError, TypeError, OSError) as exc:
        raise InvalidInput(str(exc)) from exc
    return f"Asignaciones guardadas: {count}." + (" Ejes/origen pendientes." if axes is None else "")
