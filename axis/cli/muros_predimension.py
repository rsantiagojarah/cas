"""Comandos y cálculos extraídos por responsabilidad; contratos públicos conservados."""

from __future__ import annotations
from axis.cli.muros_common import _muros_results_dir, _project, _sanitize
from axis.core.exceptions import InvalidInput
from axis.cli.tables import format_table
from axis.core.database import read_results_csv
from axis.engine.engine import run
from axis.core.database import write_results_csv


def handle_muro_nucleo(args: list[str]) -> str:
    """cas muro nucleo <nombre_muro> <L> <fy> <nivel> <hm> <Mu> [phi]"""
    pp = _project()
    if len(args) < 6:
        raise InvalidInput(
            "Uso: cas muro nucleo <nombre_muro> <L> <fy> <nivel> <hm> <Mu> [phi]\n"
            "  nombre_muro: identificador del muro (ej. Muro_E1)\n"
            "  L          : longitud del núcleo del muro (m)\n"
            "  fy         : fluencia del acero (kg/cm²)\n"
            "  nivel      : etiqueta del nivel (ej. Piso_01)\n"
            "  hm         : altura de tramo (m)\n"
            "  Mu         : momento último (Tn-m)\n"
            "  phi        : φ (opcional, por defecto 0.90)"
        )
    try:
        nombre_muro = args[0]
        L = float(args[1])
        fy = float(args[2])
        nivel = args[3]
        hm = float(args[4])
        mu = float(args[5])
        phi = float(args[6]) if len(args) > 6 else 0.90
    except ValueError:
        raise InvalidInput("L, fy, hm, Mu y phi deben ser numéricos.")
    if L <= 0 or fy <= 0 or hm <= 0 or mu <= 0 or phi <= 0:
        raise InvalidInput("L, fy, hm, Mu y phi deben ser mayores que cero.")

    results_dir = _muros_results_dir(pp)
    file_name = _sanitize(nombre_muro) + ".csv"
    muro_path = results_dir / file_name
    prev_rows = read_results_csv(pp, f"muros_nucleo/{file_name}") if muro_path.exists() else []
    h_inicial = 0.0
    if prev_rows:
        try:
            h_inicial = float(str(prev_rows[-1].get("H_total", "0")).replace(",", "."))
        except ValueError:
            pass

    data = {"L": L, "fy": fy, "phi": phi, "H_inicial": h_inicial, "niveles": [{"nivel": nivel, "hm": hm, "Mu": mu}]}
    result = run("predimension", "muro_nucleo", data)
    resultados = result.get("resultados", [])
    if not resultados:
        raise InvalidInput("No se obtuvieron resultados de predimensionamiento.")

    for fila in resultados:
        fila.update({"muro": nombre_muro, "L": L, "fy": fy, "phi": phi})

    todos = prev_rows + resultados
    out_path = write_results_csv(pp, f"muros_nucleo/{file_name}", todos)

    for i, fila in enumerate(todos):
        fila["N"] = str(i + 1)
    cols = ["N", "muro", "nivel", "hm", "H_total", "H_L", "tipo_muro", "tipo_falla", "Mu", "z", "As"]
    tabla = format_table(todos, columns=cols)
    return (
        f"Predimensionamiento de acero en núcleo de muro '{nombre_muro}' (niveles acumulados)\n\n"
        + tabla
        + f"\n\nResultados guardados en: {out_path}"
    )


def handle_muro_list(args: list[str]) -> str:
    """cas muro list  -> Lista muros con resultados y resumen básico."""
    pp = _project()
    results_dir = _muros_results_dir(pp)
    archivos = sorted(p for p in results_dir.glob("*.csv") if p.is_file())
    if not archivos:
        return "No hay muros predimensionados aún."
    resumen: list[dict] = []
    for p in archivos:
        filas = read_results_csv(pp, f"muros_nucleo/{p.name}")
        if not filas:
            continue
        try:
            h_max = float(str(filas[-1].get("H_total", "0")).replace(",", "."))
        except ValueError:
            h_max = 0.0
        resumen.append(
            {
                "muro": p.stem,
                "niveles": len(filas),
                "H_total_max": round(h_max, 2),
                "L": filas[0].get("L", ""),
                "fy": filas[0].get("fy", ""),
            }
        )
    if not resumen:
        return "No hay muros predimensionados aún."
    for i, f in enumerate(resumen):
        f["N"] = str(i + 1)
    return "Muros predimensionados (núcleo)\n\n" + format_table(resumen, columns=["N", "muro", "niveles", "H_total_max", "L", "fy"])


def handle_muro_delete(args: list[str]) -> str:
    """cas muro delete <nombre_muro>  -> Elimina resultados de un muro."""
    pp = _project()
    if not args:
        raise InvalidInput("Uso: cas muro delete <nombre_muro>")
    nombre = args[0]
    results_dir = _muros_results_dir(pp)
    path = results_dir / (_sanitize(nombre) + ".csv")
    if not path.exists():
        raise InvalidInput(f"No existe muro con nombre '{nombre}'.")
    path.unlink()
    return f"Resultados del muro '{nombre}' eliminados."
