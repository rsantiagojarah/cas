"""Sismo separation 2026: responsabilidad extraída del módulo sismo_handlers_2026."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.core.database import read_results_csv
from axis.cli.tables import format_table
from axis.sismico.tables_e030_2026 import obtener_parametros_sitio, obtener_z
from axis.sismico.etapa4_validacion_2026 import separacion_edificios
from axis.cli.sismo_context_2026 import _get_project_path


def handle_sismo_separacion(args: list[str]) -> str:
    """Paso 14 E.030: cas sismo separacion <h> <Z> <perfil|S> [da db] o forma antigua parcial."""
    if not args:
        raise InvalidInput("Uso: cas sismo separacion <h> <Z> <perfil|S> [despl_a despl_b].")
    try:
        h = float(args[0])
    except ValueError:
        raise InvalidInput("h debe ser un número (altura en m).")
    if len(args) >= 3:
        try:
            zona = int(args[1])
        except ValueError as e:
            raise InvalidInput("Z debe ser 1, 2, 3 o 4.") from e
        perfil_o_s = args[2].strip().lower()
        try:
            s_val = float(perfil_o_s)
        except ValueError:
            params = obtener_parametros_sitio(perfil_o_s, zona)
            s_val = params.get("s")
            if s_val is None:
                raise InvalidInput("No se pudo obtener S para la separacion; el perfil requiere estudio especifico.")
        despl_a = float(args[3]) if len(args) > 3 else 0.0
        despl_b = float(args[4]) if len(args) > 4 else 0.0
        sep = separacion_edificios(
            h,
            z=obtener_z(zona),
            s=s_val,
            desplazamiento_edif_a=despl_a,
            desplazamiento_edif_b=despl_b,
        )
        criterio = "s = 0.02·Z·S·h ≥ 0.03"
    else:
        despl_a = float(args[1]) if len(args) > 1 else 0.0
        despl_b = float(args[2]) if len(args) > 2 else 0.0
        sep = separacion_edificios(h, desplazamiento_edif_a=despl_a, desplazamiento_edif_b=despl_b)
        criterio = "Compatibilidad antigua: s = 0.006·h ≥ 0.03"
    salidas = [
        "Paso 14 – Separación de edificios (E.030)",
        "s ≥ 2/3 de la suma de los desplazamientos máximos de edificios adyacentes.",
        f"{criterio}. El mayor de todos estos valores será el valor de s.",
        "",
        "Tabla – Criterios y valor de s (m):",
        format_table(sep["tabla"]),
        "",
        f"→ Separación mínima a usar: s = {sep['s_final']:.4f} m",
    ]
    for advertencia in sep.get("advertencias", []):
        salidas.append(f"ADVERTENCIA: {advertencia}")
    return "\n".join(salidas)


def handle_sismo_results(args: list[str]) -> str:
    """cas sismo results. Muestra resultados guardados (espectro C vs T y edificio)."""
    path = _get_project_path()
    salidas = ["Resultados sismo (guardados en results/)\n"]
    peligro = read_results_csv(path, "sismo_peligro_espectro.csv")
    if peligro:
        salidas.append("Espectro C vs T (sismo_peligro_espectro.csv):\n" + format_table(peligro))
    else:
        salidas.append("Sin espectro. Ejecute: cas sismo <zona> <perfil> <cat> <sist> <material>")
    edificio = read_results_csv(path, "sismo_edificio.csv")
    if edificio:
        salidas.append("\nCaracterización edificio (sismo_edificio.csv):\n" + format_table(edificio))
    else:
        salidas.append("\nSin sismo_edificio.csv. Ejecute: cas sismo <zona> <perfil> <cat> <sist> <material>")
    return "\n".join(salidas)
