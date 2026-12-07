"""Comandos de diagramas de interacción exportados de ETABS."""

from __future__ import annotations
from axis.cli.diagramas_common import DIAGRAMAS_JSON, _project
from axis.core.exceptions import InvalidInput
from axis.cli.pm_plotter import plot_superficie_interaccion
from axis.core.database import read_csv
from axis.core.database import read_json
from axis.cli.diagramas_forces import read_plot_forces


def handle_diagrama_plot(args: list[str]) -> str:
    """cas diagrama plot <nombre_muro_o_seccion> [nominal|ultimo] [archivo_opcional]

    Muestra la superficie de interacción 3D (igual que Diseño_Columnas).
    Si nombre es un muro con combinaciones importadas de ETABS (TABLA 1), se usan
    automáticamente; si no, puede indicar un archivo CSV/Excel con P, M2, M3.
    Requiere: pip install matplotlib scipy
    """
    pp = _project()
    if len(args) < 1:
        raise InvalidInput(
            "Uso: cas diagrama plot <nombre_muro_o_seccion> [nominal|ultimo] [archivo]\n"
            "  nombre: muro (ej. MEX-1) o sección de diagrama; si es muro se usan combinaciones ETABS.\n"
            "  tipo: nominal | ultimo (por defecto ultimo)\n"
            "  archivo: opcional CSV/Excel con P, M2, M3 si no hay combinaciones guardadas."
        )
    nombre = args[0].strip()
    tipo = "ultimo"
    archivo_comb = None
    i = 1
    if i < len(args) and args[i].lower() in ("nominal", "ultimo"):
        tipo = args[i].lower()
        i += 1
    if i < len(args):
        archivo_comb = args[i]

    section_name, puntos, col_un_set = resolve_plot_section(pp, nombre, tipo)
    puntos_esfuerzo = read_plot_forces(pp, nombre, section_name, col_un_set, archivo_comb)
    subtit = f"{nombre} — diagrama {section_name} ({tipo}), {len(puntos)} pts"
    if puntos_esfuerzo and not archivo_comb:
        subtit += f" — {len(puntos_esfuerzo)} combinaciones ETABS (TABLA 1)"
    elif puntos_esfuerzo:
        subtit += f" — {len(puntos_esfuerzo)} combinaciones (archivo)"
    try:
        plot_superficie_interaccion(
            puntos,
            titulo="Superficie de Interacción",
            subtitulo=subtit,
            puntos_esfuerzo=puntos_esfuerzo,
        )
    except RuntimeError as e:
        raise InvalidInput(str(e)) from e
    except ValueError as e:
        raise InvalidInput(str(e)) from e

    msg = f"Gráfico mostrado: {nombre} — diagrama {section_name} ({tipo}), {len(puntos)} pts."
    if puntos_esfuerzo:
        msg += f" {len(puntos_esfuerzo)} combinaciones de carga" + (" (ETABS TABLA 1)." if not archivo_comb else " (archivo).")
    return msg


def resolve_plot_section(pp, nombre, tipo):
    diagramas = read_json(pp, DIAGRAMAS_JSON) or {}
    # Si nombre es un muro con asignación o una columna (Unique_Name), usar el diagrama asignado
    asignaciones_muro = read_csv(pp, "muro_asignaciones")
    asig_muro = next((a for a in asignaciones_muro if (a.get("muro") or "").strip() == nombre), None)
    col_un_set = None
    if asig_muro:
        # Caso muro: se usa su diagrama y luego se buscarán combinaciones en muros_multi
        nom_sec = (asig_muro.get("Diagrama_Nominal") or "").strip()
        ult_sec = (asig_muro.get("Diagrama_Ultimo") or "").strip() or nom_sec
        if nom_sec or ult_sec:
            section_name = ult_sec if tipo == "ultimo" else (nom_sec or ult_sec)
        else:
            section_name = nombre
    else:
        # Caso columna: nombre es el Unique_Name de la columna
        try:
            asignaciones_col = read_csv(pp, "col_asignaciones")
        except Exception:
            asignaciones_col = []
        asig_col = next(
            (a for a in asignaciones_col if (a.get("Unique_Name") or "").strip() == nombre),
            None,
        )
        if asig_col:
            nom_sec = (asig_col.get("Diagrama_Nominal") or "").strip()
            ult_sec = (asig_col.get("Diagrama_Ultimo") or "").strip() or nom_sec
            if nom_sec or ult_sec:
                section_name = ult_sec if tipo == "ultimo" else (nom_sec or ult_sec)
            else:
                section_name = nombre
            # Guardar el Unique_Name para graficar solo sus esfuerzos
            col_un_set = {nombre}
        else:
            # Nombre es una sección genérica (muro o columna)
            section_name = nombre
    key = f"{section_name}_{tipo}"
    puntos = diagramas.get(key)
    if not puntos or not isinstance(puntos, list):
        raise InvalidInput(
            f"No existe diagrama para '{nombre}' (sección '{section_name}', tipo '{tipo}'). "
            "Use 'cas diagrama list' y 'cas muro asignar' si es un muro."
        )

    return section_name, puntos, col_un_set
