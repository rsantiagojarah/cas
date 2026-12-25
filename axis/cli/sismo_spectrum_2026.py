"""Sismo spectrum 2026: responsabilidad extraída del módulo sismo_handlers_2026."""

from __future__ import annotations
from axis.core.exceptions import InvalidInput
from axis.cli.file_picker import seleccionar_ruta_guardado
from axis.cli.tables import format_table
from axis.cli.colors import heading, dim, yellow
from axis.sismico.etapa1_peligro_2026 import tabla_c_vs_t
from axis.sismico.etapa2_edificio import coeficiente_reduccion_r
from axis.sismico.tables_e030_2026 import obtener_parametros_sitio, obtener_u, obtener_z
from axis.cli.sismo_context_2026 import R0_VALIDOS


def _serializar_tabla_unicode_sa(filas: list[dict[str, float]]) -> str:
    lineas = [f'{fila["Periodo"]:.4f}\t{fila["Sa/g"]:.6f}' for fila in filas]
    return "\n".join(lineas) + "\n"


def _tabla_preview_sa(filas: list[dict[str, float]], limite: int = 12) -> str:
    preview = filas[:limite]
    texto = format_table(preview) if preview else "Sin datos."
    if len(filas) > limite:
        texto += f"\n... {len(filas) - limite} filas adicionales"
    return texto


def _generar_filas_sa_g_2026(
    zona: int,
    categoria: str,
    perfil: str,
    r0: float,
    ia: float,
    ip: float,
) -> tuple[list[dict[str, float]], list[str], dict[str, float]]:
    z = obtener_z(zona)
    params = obtener_parametros_sitio(perfil, zona)
    advertencias = list(params.get("advertencias", []))
    if params.get("requiere_estudio") or params.get("tp") is None or params.get("s") is None:
        estado = params.get("estado", "requiere_estudio")
        if estado == "requiere_respuesta_sitio":
            raise InvalidInput("Zona 4 + perfil S4 requiere analisis de respuesta de sitio.")
        if perfil.strip().lower() == "s5":
            raise InvalidInput("Perfil S5 requiere tratamiento especial y no puede cerrarse con el flujo actual.")
        raise InvalidInput("El perfil de suelo requiere estudio o datos adicionales para cerrar el calculo.")
    u = obtener_u(categoria)
    if categoria.strip().upper() in {"A", "B"} and zona == 4:
        advertencias.append("Categoria A/B en zona 4: la verificacion de Ts por H/V no esta disponible en el flujo actual.")
    if abs(ia - 1.0) > 1e-6 or abs(ip - 1.0) > 1e-6:
        advertencias.append(
            "Con Ia/Ip ingresados manualmente no se puede verificar si la irregularidad es extrema o restringida por categoria/zona."
        )
    r = coeficiente_reduccion_r(r0, ia, ip)
    periodos = [round(i * 0.05, 4) for i in range(1, int(15.0 / 0.05) + 1)]
    filas = [
        {"Periodo": round(t, 4), "Sa/g": round(z * u * c * params["s"] / r, 6)}
        for t, c in tabla_c_vs_t(params["tp"], params["tl"], periodos=periodos)
    ]
    return (
        filas,
        advertencias,
        {
            "z": z,
            "u": u,
            "s": params["s"],
            "tp": params["tp"],
            "tl": params["tl"],
            "r": r,
        },
    )


def handle_sismo_exportar_sa(args: list[str], selector=seleccionar_ruta_guardado) -> str:
    if len(args) != 8:
        raise InvalidInput("Uso: cas sismo 2026 <sentido> Z U perfil R Ia Ip Sa")
    sentido = args[0].strip().upper()
    if sentido not in ("X", "Y"):
        raise InvalidInput("Sentido debe ser X o Y.")
    try:
        zona = int(args[1])
        r0 = float(args[4])
        ia = float(args[5])
        ip = float(args[6])
    except ValueError:
        raise InvalidInput("Z, R, Ia e Ip deben ser numeros validos.")
    if r0 not in R0_VALIDOS:
        raise InvalidInput("R debe ser 8, 7, 6, 5, 4, 3.5 o 3.")
    categoria = args[2].strip().upper()
    perfil = args[3].strip().lower()
    filas, advertencias, meta = _generar_filas_sa_g_2026(zona, categoria, perfil, r0, ia, ip)
    ruta = selector(
        titulo="Guardar espectro ETABS E.030 2026",
        archivo_inicial=f"espectro_etabs_2026_{sentido}.txt",
        extension_defecto=".txt",
        tipos_archivo=[("Texto Unicode", "*.txt"), ("Todos los archivos", "*.*")],
    )
    salidas = [
        heading(f"TABLA ETABS E.030 2026 - SENTIDO {sentido}\n") + dim("=" * 50),
        dim(
            f"Parametros: Z={meta['z']:.2f}, U={meta['u']:.2f}, S={meta['s']:.2f}, "
            f"Tp={meta['tp']:.2f}, Tl={meta['tl']:.2f}, R={meta['r']:.4f}"
        ),
        dim("Archivo ETABS: 2 columnas tabuladas sin cabecera. Use 'Header Lines to Skip = 0'."),
    ]
    if advertencias:
        salidas.append(yellow("ADVERTENCIAS NORMATIVAS\n" + "\n".join(f"- {msg}" for msg in advertencias)))
    salidas.append(_tabla_preview_sa(filas))
    if ruta is None:
        salidas.append(yellow("Guardado cancelado. No se genero archivo."))
        return "\n\n".join(salidas)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(_serializar_tabla_unicode_sa(filas), encoding="ascii")
    salidas.append(dim(f"Archivo ETABS guardado en: {ruta}"))
    return "\n\n".join(salidas)
