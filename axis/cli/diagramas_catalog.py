"""Comandos de diagramas de interacción exportados de ETABS."""

from __future__ import annotations
from axis.cli.diagramas_common import DIAGRAMAS_JSON, _project
from axis.core.exceptions import InvalidInput
from pathlib import Path
import csv
from axis.cli.tables import format_table
from axis.data.interaction_parser import import_from_excel
from axis.core.database import read_json
from axis.cli.file_picker import seleccionar_archivo_diagrama
from axis.core.database import write_json


def handle_diagrama_add(args: list[str]) -> str:
    """cas diagrama add <nombre_seccion> <nominal|ultimo> [archivo]

    Importa un diagrama de interacción en la base de datos del proyecto.
    Si no se pasa archivo, se abre una ventana para elegir Excel o CSV.
    CSV: columnas P, M2, M3, angle. Excel: formato SAP2000 (Curve/ángulo, P, M2, M3).
    """
    pp = _project()
    if len(args) < 2:
        raise InvalidInput(
            "Uso: cas diagrama add <nombre_seccion> <nominal|ultimo> [archivo]\n"
            "  nombre_seccion: identificador (ej. Muro_400x20, Col_50x50)\n"
            "  tipo: nominal | ultimo\n"
            "  archivo: opcional; si no se indica, se abre ventana para seleccionar Excel o CSV."
        )
    nombre = args[0].strip()
    tipo = args[1].lower()
    if tipo not in ("nominal", "ultimo"):
        raise InvalidInput("tipo debe ser 'nominal' o 'ultimo'.")

    if len(args) >= 3:
        path = Path(args[2])
    else:
        path = seleccionar_archivo_diagrama(titulo=f"Diagrama {tipo} - {nombre} (Excel o CSV)")
        if path is None:
            raise InvalidInput("No se seleccionó ningún archivo.")
    if not path.is_absolute():
        path = Path.cwd() / path
    if not path.exists():
        raise InvalidInput(f"Archivo no encontrado: {path}")

    suf = path.suffix.lower()
    if suf in (".xlsx", ".xls"):
        try:
            puntos = import_from_excel(path)
        except ValueError as e:
            raise InvalidInput(str(e)) from e
        if not puntos:
            raise InvalidInput("Excel sin puntos válidos (formato SAP2000 esperado).")
    else:
        puntos = []
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                puntos.append(
                    {
                        "p": float(row["P"] if "P" in row else row["p"]),
                        "m2": float(row["M2"] if "M2" in row else row["m2"]),
                        "m3": float(row["M3"] if "M3" in row else row["m3"]),
                        "angle": float(row.get("angle", row.get("Angle", 0))),
                    }
                )
        if not puntos:
            raise InvalidInput("CSV sin datos válidos (se esperan columnas P, M2, M3, angle).")

    from axis.interaction import InteractionSurface

    try:
        InteractionSurface(puntos)
    except ValueError as exc:
        raise InvalidInput(f"Diagrama incompleto o inválido: {exc}") from exc
    diagramas = read_json(pp, DIAGRAMAS_JSON) or {}
    key = f"{nombre}_{tipo}"
    diagramas[key] = puntos
    write_json(pp, DIAGRAMAS_JSON, diagramas)
    return f"Diagrama '{nombre}' ({tipo}) importado: {len(puntos)} puntos. Base de datos actualizada."


def handle_diagrama_list(args: list[str]) -> str:
    """cas diagrama list  -> Lista todas las secciones y diagramas (muros y columnas)."""
    pp = _project()
    diagramas = read_json(pp, DIAGRAMAS_JSON) or {}
    if not diagramas:
        return "No hay diagramas de interacción. Use 'cas diagrama add <nombre> <nominal|ultimo> <archivo.csv>'."

    secciones: dict[str, dict] = {}
    for key, puntos in diagramas.items():
        if "_nominal" in key:
            sec = key.replace("_nominal", "")
            tipo = "nominal"
        elif "_ultimo" in key:
            sec = key.replace("_ultimo", "")
            tipo = "ultimo"
        else:
            sec = key
            tipo = "?"
        if sec not in secciones:
            secciones[sec] = {"nombre": sec, "nominal": "-", "ultimo": "-"}
        n_pts = len(puntos) if isinstance(puntos, list) else 0
        secciones[sec][tipo] = f"{n_pts} pts"

    rows = []
    for sec in sorted(secciones.keys()):
        s = secciones[sec]
        rows.append(
            {
                "Sección": s["nombre"],
                "Nominal": s["nominal"],
                "Último": s["ultimo"],
            }
        )
    return "Diagramas de interacción (muros y columnas)\n\n" + format_table(rows, columns=["Sección", "Nominal", "Último"])
