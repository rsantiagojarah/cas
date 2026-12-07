"""Columnas diagram data: responsabilidad extraída del módulo handlers_columnas."""

from __future__ import annotations
from pathlib import Path
from axis.core.database import read_results_csv


def _nombres_diagramas_disponibles(diagramas: dict) -> set[str]:
    names: set[str] = set()
    for key in diagramas:
        if key.endswith("_nominal"):
            names.add(key.replace("_nominal", ""))
        elif key.endswith("_ultimo"):
            names.add(key.replace("_ultimo", ""))
    return names


def _puntos_superficie_diagrama(diagramas: dict, section_name: str) -> list[dict] | None:
    """Superficie última si existe; si no, nominal (igual que verificación P-M)."""
    key_ult = f"{section_name}_ultimo"
    key_nom = f"{section_name}_nominal"
    pts = diagramas.get(key_ult) or diagramas.get(key_nom)
    if pts and isinstance(pts, list):
        return pts
    return None


def _columnas_asignadas_a_diagrama(
    asignaciones: list[dict],
    section_name: str,
    props_unique: set[str] | None = None,
) -> set[str]:
    """Columnas cuyo diagrama nominal o último coincide con section_name."""
    section = section_name.strip()
    uns: set[str] = set()
    for a in asignaciones:
        un = str(a.get("Unique_Name", "")).strip().upper()
        if not un:
            continue
        if props_unique is not None and un not in props_unique:
            continue
        nom = str(a.get("Diagrama_Nominal", "")).strip()
        ult = str(a.get("Diagrama_Ultimo", "")).strip()
        if nom == section or ult == section:
            uns.add(un)
    return uns


def _clave_ratio_verif(story: str, un: str, load_case: str, pu: float) -> tuple:
    """Clave única: mismo nombre de caso puede tener Pu distinto (SX+ / SX-)."""
    return (
        story.strip(),
        un.strip().upper(),
        load_case.strip(),
        round(float(pu), 4),
    )


def _esfuerzos_para_diagrama(
    esfuerzos_fin: list[dict],
    columnas: set[str],
    ratios_verif: dict[tuple, str | float] | None = None,
) -> list[dict]:
    """Lista de puntos para el gráfico; ratios_verif clave (Story, UN, caso, Pu)."""
    out: list[dict] = []
    for r in esfuerzos_fin:
        if str(r.get("Unique_Name", "")).strip().upper() not in columnas:
            continue
        story = str(r.get("Story", "")).strip()
        un = str(r.get("Unique_Name", "")).strip()
        lc = str(r.get("Load_Case", r.get("Output_Case", r.get("Output Case", "")))).strip()
        p = float(r.get("P", 0))
        row = {
            "P": p,
            "M2": float(r.get("M2", 0)),
            "M3": float(r.get("M3", 0)),
            "Story": story,
            "Unique_Name": un,
            "Load_Case": lc,
        }
        if ratios_verif is not None:
            ratio = ratios_verif.get(_clave_ratio_verif(story, un, lc, p))
            if ratio is not None:
                row["Ratio"] = ratio
        out.append(row)
    return out


def _mapa_ratios_verificacion(
    pp: Path,
    columnas: set[str],
) -> dict[tuple, str | float]:
    """Ratio por (Story, UN, Load_Case, Pu) desde verificacion_pm.csv."""
    rows = read_results_csv(pp, "columnas/verificacion_pm.csv")
    m: dict[tuple, str | float] = {}
    for r in rows:
        un = str(r.get("Unique_Name", "")).strip().upper()
        if un not in columnas:
            continue
        pu = float(r.get("Pu", r.get("P", 0)))
        key = _clave_ratio_verif(
            str(r.get("Story", "")),
            un,
            str(r.get("Load_Case", "")),
            pu,
        )
        m[key] = r.get("Ratio", "")
    return m


def _diagnostico_pm_diagrama(
    section_name: str,
    tipo_sup: str,
    puntos: list[dict],
    columnas: set[str],
    esfuerzos_fin: list[dict],
    asignaciones: list[dict],
    diagramas: dict,
) -> str:
    """Texto de diagnóstico: rango P, esfuerzos fuera de rango y top ratios."""
    from axis.columnas.analysis import (
        InteractionSurface,
        compute_pm_verification,
        _ratio_float,
    )

    surface = InteractionSurface(puntos)
    p_min, p_max = surface.p_bounds()
    esf_filt = [r for r in esfuerzos_fin if str(r.get("Unique_Name", "")).strip().upper() in columnas]
    asig_filt = [a for a in asignaciones if str(a.get("Unique_Name", "")).strip().upper() in columnas]
    nominales = {k.replace("_nominal", ""): v for k, v in diagramas.items() if "_nominal" in k}
    ultimos = {k.replace("_ultimo", ""): v for k, v in diagramas.items() if "_ultimo" in k}
    verif = compute_pm_verification(esf_filt, asig_filt, nominales, ultimos)

    n_fuera_p = sum(1 for r in verif if r.get("P_En_Rango") == "No")
    n_no_cumple = sum(1 for r in verif if r.get("Cumple") == "No")

    lineas = [
        f"--- Diagnostico P-M: {section_name} ({tipo_sup}) ---",
        f"  Rango P del diagrama: {p_min:.3f} a {p_max:.3f} Tn",
        f"  Columnas: {', '.join(sorted(columnas))}",
        f"  Esfuerzos graficados: {len(esf_filt)} | Verificados: {len(verif)}",
        f"  Pu fuera del diagrama: {n_fuera_p} (naranja en el grafico)",
        f"  No cumplen P-M: {n_no_cumple}",
    ]

    fuera = [r for r in verif if r.get("P_En_Rango") == "No"]
    if fuera:
        lineas.append("  Combinaciones con Pu fuera del diagrama:")
        for r in fuera[:12]:
            lineas.append(
                f"    Col {r.get('Unique_Name')} | {r.get('Load_Case')} | " f"Pu={r.get('Pu')} Tn | M2={r.get('M2')} M3={r.get('M3')}"
            )
        if len(fuera) > 12:
            lineas.append(f"    ... y {len(fuera) - 12} mas")

    top = sorted(verif, key=lambda r: -_ratio_float(r.get("Ratio", 0)))[:8]
    if top:
        lineas.append("  Mayores ratios (demanda/capacidad):")
        for r in top:
            ratio = r.get("Ratio", "")
            lineas.append(
                f"    Col {r.get('Unique_Name')} | {r.get('Load_Case')} | "
                f"Pu={r.get('Pu')} | Ratio={ratio} | P_en_rango={r.get('P_En_Rango')} | {r.get('Cumple')}"
            )

    return "\n".join(lineas)
