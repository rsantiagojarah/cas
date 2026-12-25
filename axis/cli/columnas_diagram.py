"""Columnas diagram: responsabilidad extraída del módulo handlers_columnas."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.core.database import read_csv, read_results_csv, read_json
from axis.cli.columnas_common import _project
from axis.cli.columnas_diagram_data import (
    _columnas_asignadas_a_diagrama,
    _diagnostico_pm_diagrama,
    _esfuerzos_para_diagrama,
    _mapa_ratios_verificacion,
    _nombres_diagramas_disponibles,
    _puntos_superficie_diagrama,
)


def handle_columna_diagrama(args: list[str]) -> str:
    """cas columna diagrama [nombre_seccion] [--diag]

    Abre el gráfico 3D sin mensajes en consola. --diag opcional: resumen P-M en texto.
    Requiere: pip install matplotlib scipy
    """
    show_diag = False
    rest: list[str] = []
    for a in args:
        if a.strip().lower() in ("--diag", "-d"):
            show_diag = True
        else:
            rest.append(a)

    pp = _project()
    from axis.data.column_project import load_design

    try:
        data = load_design(pp)
    except (ValueError, OSError) as exc:
        raise InvalidInput(str(exc)) from exc

    esfuerzos_fin = [dict(r, P=r["Plot_P"], M2=r["Plot_M2"], M3=r["Plot_M3"], Output_Case=r["Load_Case"], Ratio=r["Plot_Ratio"])
                     for r in data["tables"].get("verificacion_pm", []) if r.get("Plot_P") is not None]
    if not esfuerzos_fin:
        raise InvalidInput("Sin esfuerzos finales. Ejecute antes 'cas columna esfuerzos-fin' (o 'cas columna diseno').")
    diagramas = read_json(pp, "diagramas.json") or {}
    disponibles = _nombres_diagramas_disponibles(diagramas)
    if not disponibles:
        raise InvalidInput("No hay diagramas cargados. Use 'cas diagrama add <nombre> nominal <archivo>'.")
    asignaciones = read_csv(pp, "col_asignaciones")
    props = read_csv(pp, "col_props")
    props_unique = {str(r.get("Unique_Name", "")).strip().upper() for r in props}

    if rest:
        section_name = rest[0].strip()
        if section_name not in disponibles:
            raise InvalidInput(f"No existe diagrama '{section_name}'. Disponibles: {sorted(disponibles)}")
    else:
        asignados: set[str] = set()
        for a in asignaciones:
            for k in ("Diagrama_Nominal", "Diagrama_Ultimo"):
                s = str(a.get(k, "")).strip()
                if s:
                    asignados.add(s)
        section_name = next((s for s in sorted(disponibles) if s in asignados), None)
        if section_name is None:
            section_name = sorted(disponibles)[0]

    puntos = _puntos_superficie_diagrama(diagramas, section_name)
    if not puntos:
        raise InvalidInput(f"El diagrama '{section_name}' no tiene puntos válidos.")

    columnas = _columnas_asignadas_a_diagrama(asignaciones, section_name, props_unique or None)
    if not columnas:
        raise InvalidInput(
            f"Ninguna columna con propiedades está asignada al diagrama '{section_name}'.\n"
            "Use 'cas columna asignar <UN> <Nominal> [Ultimo]'."
        )

    ratios_map = {}
    puntos_esfuerzo = _esfuerzos_para_diagrama(esfuerzos_fin, columnas, ratios_verif=ratios_map or None)
    if not puntos_esfuerzo:
        raise InvalidInput(f"Sin esfuerzos finales para columnas asignadas a '{section_name}'.")

    tipo_sup = "ultimo" if diagramas.get(f"{section_name}_ultimo") else "nominal"
    cols_txt = ", ".join(sorted(columnas))
    from axis.columnas.analysis import InteractionSurface
    from axis.cli.pm_plotter import plot_superficie_interaccion

    surface = InteractionSurface(puntos)
    p_rango = surface.p_bounds()

    try:
        plot_superficie_interaccion(
            puntos,
            titulo="Superficie de Interacción P-M2-M3",
            subtitulo=(
                f"Diagrama {section_name} ({tipo_sup}) — {len(puntos_esfuerzo)} esfuerzos — "
                f"P=[{p_rango[0]:.1f}, {p_rango[1]:.1f}] Tn — columnas: {cols_txt}"
            ),
            puntos_esfuerzo=puntos_esfuerzo,
            p_rango=p_rango,
        )
    except RuntimeError as e:
        raise InvalidInput(str(e)) from e

    if show_diag:
        return _diagnostico_pm_diagrama(section_name, tipo_sup, puntos, columnas, esfuerzos_fin, asignaciones, diagramas,
                                        verificacion=data["tables"]["verificacion_pm"])
    return ""
