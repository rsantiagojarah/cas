"""Comandos de diagramas de interacción exportados de ETABS."""

from __future__ import annotations
from axis.cli.diagramas_common import DIAGRAMAS_JSON, _project, _sanitize
from axis.core.exceptions import InvalidInput
from axis.core.database import read_csv
from axis.core.database import read_json
from axis.core.database import read_results_csv


def handle_diagrama_check_pm(args: list[str]) -> str:
    """cas diagrama check-pm <nombre_muro> <Story> <Combinación>

    Verificación P-M para una sola combinación: muestra P, M2, M3, θ, Mu_equiv,
    Cap(P,θ) y Ratio para revisar la interpolación contra la superficie asignada.
    """
    import math

    pp = _project()
    if len(args) < 3:
        raise InvalidInput(
            "Uso: cas diagrama check-pm <nombre_muro> <Story> <Combinación>\n" '  Ej: cas diagrama check-pm MEX-1 Story3 "1.25(CM+CV)+SX"'
        )
    nombre_muro = args[0].strip()
    story = args[1].strip()
    location = args[-1].title() if args[-1].lower() in ("top", "bottom") else None
    comb = " ".join(args[2:-1] if location else args[2:]).strip()

    asignaciones = read_csv(pp, "muro_asignaciones")
    asig = next((a for a in asignaciones if (a.get("muro") or "").strip() == nombre_muro), None)
    if not asig:
        raise InvalidInput(f"No hay asignación de diagrama para muro '{nombre_muro}'.")
    ult_sec = (asig.get("Diagrama_Ultimo") or "").strip() or (asig.get("Diagrama_Nominal") or "").strip()
    if not ult_sec:
        raise InvalidInput(f"Muro '{nombre_muro}' no tiene diagrama último asignado.")

    diagramas = read_json(pp, DIAGRAMAS_JSON) or {}
    pts = diagramas.get(f"{ult_sec}_ultimo")
    if not pts or not isinstance(pts, list):
        raise InvalidInput(f"No existe diagrama '{ult_sec}' (ultimo/nominal) en la base de datos.")

    comb_path = f"muros_multi/{_sanitize(nombre_muro)}_combinaciones.csv"
    rows = read_results_csv(pp, comb_path)
    if not rows:
        raise InvalidInput(f"No hay combinaciones guardadas para '{nombre_muro}'. Ejecute 'cas muro etabs-diseno' primero.")

    # Buscar fila que coincida con Story y Combinación (Output Case)
    candidatos = []
    for r in rows:
        st = str(r.get("Story", "")).strip()
        oc = str(r.get("Output Case", r.get("Output_Case", ""))).strip()
        if st == story and oc == comb and (location is None or str(r.get("Location", "")).title() == location):
            candidatos.append(r)
    if len(candidatos) > 1:
        raise InvalidInput("Hay varios extremos/pasos; añada Top o Bottom o seleccione un único paso.")
    candidato = candidatos[0] if candidatos else None
    if not candidato:
        disponibles = [f"{r.get('Story')} | {r.get('Output Case','')}" for r in rows[:5]]
        raise InvalidInput(f"No se encontró combinación Story='{story}', Combinación='{comb}'.\n" f"Ejemplos en archivo: {disponibles}")

    P = float(candidato.get("P", 0))
    M2 = float(candidato.get("M2", 0))
    M3 = float(candidato.get("M3", 0))
    original = (P, M2, M3)
    from axis.muros.coordinates import assignment_transform, transform_demand

    try:
        P, M2, M3 = transform_demand(P, M2, M3, **assignment_transform(asig))
    except ValueError as exc:
        raise InvalidInput(str(exc)) from exc
    angle_rad = math.atan2(M2, M3)
    angle_deg = math.degrees(angle_rad)
    if angle_deg < 0:
        angle_deg += 360.0
    mu_equiv = math.sqrt(M2 * M2 + M3 * M3)

    from axis.columnas.analysis import InteractionSurface

    surface = InteractionSurface(pts)
    try:
        cap = surface.get_moment_nominal(P, angle_deg) if surface.pu_en_rango(P, tol=0) else 0.0
    except Exception as e:
        raise InvalidInput(f"Error al interpolar en superficie: {e}") from e
    ratio = surface.demand_ratio(P, M2, M3)
    cumple = "✓" if ratio <= 1.0 else "✗"

    lines = [
        "",
        "=" * 60,
        "  CHECK P-M — UNA COMBINACIÓN",
        "=" * 60,
        f"  Muro: {nombre_muro}   Diagrama: {ult_sec} (último)   {len(pts)} pts",
        f"  Story: {story}   Combinación: {comb}",
        "",
        "  Entrada (ETABS TABLA 1):",
        f"    P   = {original[0]:+.2f} Tn",
        f"    M2  = {original[1]:+.2f} Tn·m",
        f"    M3  = {original[2]:+.2f} Tn·m",
        f"  Referencia del diagrama: P={P:+.2f}; M2={M2:+.2f}; M3={M3:+.2f}",
        "",
        "  Cálculo:",
        f"    θ (deg)   = atan2(M2, M3) = {angle_deg:.4f}°  (0°=M3 largo, 90°=M2)",
        f"    Mu_equiv  = √(M2²+M3²)   = {mu_equiv:.4f} Tn·m",
        f"    Cap(P,θ)  = superficie.get_moment_nominal(P, θ) = {cap:.4f} Tn·m",
        f"    Ratio     = demanda/capacidad radial 3D = {ratio:.4f}  {cumple}",
        "",
        "=" * 60,
    ]
    return "\n".join(lines)
