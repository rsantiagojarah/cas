"""Comandos y cálculos extraídos por responsabilidad; contratos públicos conservados."""

from __future__ import annotations
from axis.cli.muros_common import _muros_results_dir, _project, _sanitize
from axis.core.exceptions import InvalidInput
from axis.data.etabs_table_reader import clear_table_cache
from axis.cli.tables import format_table
from axis.data.etabs_table_reader import get_table
from axis.engine.engine import run
from axis.core.database import write_results_csv


def handle_muro_etabs(args: list[str]) -> str:
    """cas muro etabs <nombre_muro> <L> <fy> <pier_name> [phi]"""
    pp = _project()
    if len(args) < 4:
        raise InvalidInput("Uso: cas muro etabs <nombre_muro> <L> <fy> <pier_name> [phi]")
    nombre_muro = args[0]
    try:
        L = float(args[1])
        fy = float(args[2])
        phi = float(args[4]) if len(args) > 4 else 0.90
    except ValueError:
        raise InvalidInput("L, fy y phi deben ser numéricos.")
    pier_name = args[3]
    if L <= 0 or fy <= 0 or phi <= 0:
        raise InvalidInput("L, fy y phi deben ser mayores que cero.")

    clear_table_cache()
    df = get_table("Pier Forces", log=True)
    if df is None or df.empty:
        raise InvalidInput("No se pudo leer 'Pier Forces' desde ETABS.")
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    if not {"story", "pier", "outputcase", "m3"}.issubset(df.columns):
        raise InvalidInput("Columnas esperadas (Story, Pier, OutputCase, M3) no encontradas.")

    pier_filtro = str(pier_name).strip()
    df = df[df["pier"].astype(str) == pier_filtro]
    if df.empty:
        raise InvalidInput(f"No se encontraron filas para Pier '{pier_filtro}'.")

    name_upper = pier_filtro.upper()
    tiene_x, tiene_y = "X" in name_upper, "Y" in name_upper
    if tiene_x and not tiene_y:
        sentido = "X"
        # Combinaciones con sismo en X: nombre contiene SX, CSX o SPX
        mask_sismo = df["outputcase"].astype(str).str.upper().str.contains(r"SX|CSX|SPX", regex=True)
    elif tiene_y and not tiene_x:
        sentido = "Y"
        # Combinaciones con sismo en Y: nombre contiene SY, CSY o SPY
        mask_sismo = df["outputcase"].astype(str).str.upper().str.contains(r"SY|CSY|SPY", regex=True)
    else:
        raise InvalidInput("No se pudo determinar sentido (X/Y) del nombre del Pier.")

    df = df[mask_sismo]
    if df.empty:
        raise InvalidInput(
            f"Sin filas para Pier='{pier_filtro}' con combinaciones de sismo en {sentido}. "
            "Verifique que los Output Case contengan SX/CSX (sentido X) o SY/CSY (sentido Y)."
        )

    df["M3_num"] = df["m3"].astype(float)
    # Mu por piso = mayor |M3| entre todas las combinaciones con sismo en esa dirección
    df["M3_abs"] = df["M3_num"].abs()
    df_group = df.groupby("story", as_index=False)["M3_abs"].max()
    df_group = df_group.rename(columns={"M3_abs": "M3_num"})

    story_df = get_table("Story Definitions", log=True)
    if story_df is None or story_df.empty:
        raise InvalidInput("No se pudo leer 'Story Definitions' desde ETABS.")
    story_df = story_df.copy()
    story_df.columns = [str(c).strip().lower() for c in story_df.columns]
    if "story" not in story_df.columns or "height" not in story_df.columns:
        raise InvalidInput("'Story Definitions' sin columnas 'Story'/'Height'.")

    alturas: dict[str, float] = {}
    elevaciones: dict[str, float] = {}
    for _, fila in story_df.iterrows():
        sn = str(fila["story"])
        try:
            alturas[sn] = float(fila["height"])
        except (TypeError, ValueError):
            continue
        if "elevation" in story_df.columns:
            try:
                elevaciones[sn] = float(fila["elevation"])
            except (TypeError, ValueError):
                pass

    stories = df_group["story"].astype(str).tolist()
    if elevaciones:
        stories_sorted = sorted(stories, key=lambda s: elevaciones.get(s, 0.0))
    else:
        try:
            stories_sorted = sorted(stories, key=lambda s: float("".join(ch for ch in str(s) if ch.isdigit() or ch == ".") or "0"))
        except Exception:
            stories_sorted = sorted(stories)

    niveles = []
    for story in stories_sorted:
        fila = df_group[df_group["story"].astype(str) == story].iloc[0]
        Mu = float(fila["M3_num"])
        hm_val = alturas.get(str(story), 0.0)
        if hm_val <= 0.0:
            raise InvalidInput(f"Sin altura válida para Story '{story}'.")
        niveles.append({"nivel": str(story), "hm": hm_val, "Mu": Mu})

    if not niveles:
        raise InvalidInput("No se obtuvieron momentos M3 ni alturas.")

    data = {"L": L, "fy": fy, "phi": phi, "H_inicial": 0.0, "niveles": niveles}
    result = run("predimension", "muro_nucleo", data)
    resultados = result.get("resultados", [])
    if not resultados:
        raise InvalidInput("Sin resultados de predimensionamiento desde ETABS.")

    for fila in resultados:
        fila.update({"muro": nombre_muro, "L": L, "fy": fy, "phi": phi})

    results_dir = _muros_results_dir(pp)
    file_name = _sanitize(nombre_muro) + ".csv"
    out_path = write_results_csv(pp, f"muros_nucleo/{file_name}", resultados)

    for i, fila in enumerate(resultados):
        fila["N"] = str(i + 1)
    cols = ["N", "muro", "nivel", "H_total", "H_L", "tipo_muro", "tipo_falla", "Mu", "z", "As"]
    tabla = format_table(resultados, columns=cols)
    return (
        f"Predimensionamiento de muro '{nombre_muro}' desde ETABS (Pier '{pier_filtro}', sismo {sentido})\n\n"
        + tabla
        + f"\n\nResultados guardados en: {out_path}"
    )
