"""Comandos y cálculos extraídos por responsabilidad; contratos públicos conservados."""

from __future__ import annotations
from axis.cli.muros_common import _DEF_FIELDS, _PISOS_FIELDS, _project, _sanitize
from axis.core.exceptions import InvalidInput
from axis.cli.tables import format_table
from axis.core.database import read_csv
from axis.core.database import read_results_csv
from axis.core.database import write_csv


def handle_muro_results(args: list[str]) -> str:
    """cas muro results [nombre]  -> Muestra resultados de diseño."""
    pp = _project()
    results_dir = pp / "results" / "muros_diseno"
    if not results_dir.exists():
        return "No hay resultados de diseño de muros. Use 'cas muro diseno' primero."

    nombre = args[0] if args else None
    if nombre:
        fname = _sanitize(nombre) + ".csv"
        rows = read_results_csv(pp, f"muros_diseno/{fname}")
        if not rows:
            raise InvalidInput(f"Sin resultados para muro '{nombre}'.")
    else:
        rows = []
        for p in sorted(results_dir.glob("*.csv")):
            rows.extend(read_results_csv(pp, f"muros_diseno/{p.name}"))
        if not rows:
            return "No hay resultados de diseño de muros."

    summary: list[dict] = []
    for i, r in enumerate(rows):
        summary.append(
            {
                "N": str(i + 1),
                "nombre": r.get("nombre", ""),
                "flexion": "OK" if r.get("flexion_ok") in (True, "True") else "FALLA",
                "agriet.": "OK" if r.get("cracking_ok") in (True, "True") else "FALLA",
                "corte": "OK" if r.get("corte_ok") in (True, "True") else "FALLA",
                "borde": "SI" if r.get("borde_requiere") in (True, "True") else "NO",
                "rho_h": r.get("rho_h", ""),
                "rho_v": r.get("rho_v", ""),
                "diseno": "OK" if r.get("diseno_ok") in (True, "True") else "FALLA",
            }
        )

    cols = ["N", "nombre", "flexion", "agriet.", "corte", "borde", "rho_h", "rho_v", "diseno"]
    tabla = format_table(summary, columns=cols)
    return "Resultados de diseno de muros (RNE E.060)\n\n" + tabla


def handle_muro_results_delete(args: list[str]) -> str:
    """cas muro results-delete <nombre>  -> Elimina resultados de diseño (piso único)."""
    pp = _project()
    if not args:
        raise InvalidInput("Uso: cas muro results-delete <nombre>")
    nombre = args[0]
    results_dir = pp / "results" / "muros_diseno"
    if not results_dir.exists():
        raise InvalidInput("No hay resultados de diseño de muros para borrar.")
    fname = _sanitize(nombre) + ".csv"
    path = results_dir / fname
    if not path.exists():
        raise InvalidInput(f"No existe archivo de resultados para muro '{nombre}'.")
    path.unlink()
    return f"Resultados de diseño de muro '{nombre}' eliminados."


def handle_muro_multi_results(args: list[str]) -> str:
    """cas muro multi-results [nombre]  -> Resultados multipiso."""
    pp = _project()
    res_dir = pp / "results" / "muros_multi"
    if not res_dir.exists():
        return "No hay resultados multipiso. Use 'cas muro multi ...' primero."

    nombre = args[0] if args else None
    rows = []
    for p in sorted(res_dir.glob("*.csv")):
        if nombre and not p.stem.startswith(_sanitize(nombre)):
            continue
        rows.extend(read_results_csv(pp, f"muros_multi/{p.name}"))
    if not rows:
        return "No hay resultados multipiso."

    summary = []
    for i, r in enumerate(rows):
        summary.append(
            {
                "N": str(i + 1),
                "nombre": r.get("nombre", ""),
                "piso": r.get("piso", ""),
                "flexion": "OK" if r.get("flexion_ok") in (True, "True") else "FALLA",
                "corte": "OK" if r.get("corte_ok") in (True, "True") else "FALLA",
                "borde": "SI" if r.get("borde_requiere_piso") in (True, "True") else "NO",
                "rho_h": r.get("rho_h", ""),
                "diseno": "OK" if r.get("diseno_ok") in (True, "True") else "FALLA",
            }
        )
    cols = ["N", "nombre", "piso", "flexion", "corte", "borde", "rho_h", "diseno"]
    return "Resultados multipiso (RNE E.060)\n\n" + format_table(summary, columns=cols)


def handle_muro_multi_delete(args: list[str]) -> str:
    """cas muro multi-delete <nombre>  -> Elimina resultados multipiso y datos asociados."""
    pp = _project()
    if not args:
        raise InvalidInput("Uso: cas muro multi-delete <nombre>")
    nombre = args[0]
    name_s = _sanitize(nombre)

    # Borrar resultados multipiso (un archivo por piso + combinaciones)
    res_dir = pp / "results" / "muros_multi"
    if res_dir.exists():
        for p in res_dir.glob("*.csv"):
            if p.stem.startswith(name_s):
                p.unlink()

    # Borrar definicion y pisos asociados
    defs = read_csv(pp, "muros_def")
    defs_new = [r for r in defs if r.get("nombre") != nombre]
    write_csv(pp, defs_new, "muros_def", _DEF_FIELDS)

    pisos = read_csv(pp, "muros_pisos")
    pisos_new = [r for r in pisos if r.get("muro") != nombre]
    write_csv(pp, pisos_new, "muros_pisos", _PISOS_FIELDS)

    return f"Resultados multipiso y datos del muro '{nombre}' eliminados."
