"""Comandos y cálculos extraídos por responsabilidad; contratos públicos conservados."""

from __future__ import annotations
from axis.cli.muros_capacity import _filtrar_pier_forces
from axis.cli.muros_common import _DEF_FIELDS, _PISOS_FIELDS, _project
from axis.core.exceptions import InvalidInput
from axis.data.etabs_table_reader import clear_table_cache
from axis.cli.tables import format_table
from axis.core.database import read_csv
from axis.core.database import write_csv
from axis.cli.muros_demands import _envolvente_por_piso, _leer_story_definitions


def handle_muro_etabs_import(args: list[str]) -> str:
    """cas muro etabs-import <nombre> <lm> <t> <fc> <fy> <fyt> <pier>

    PASO 2: Importa solicitaciones desde ETABS y muestra TABLA 1.
    Filtros (identico a Muros_Estructurales):
      - Location = Top/Bottom
      - Combinaciones: 1.4CM+1.7CV, 1.25(CM+CV)+SX/SY, 0.9CM+SX/SY
    Columnas: Story, Output Case, P, V2, V3, T, M2, M3
    """
    pp = _project()
    if len(args) < 7:
        raise InvalidInput("Uso: cas muro etabs-import <nombre> <lm> <t> <fc> <fy> <fyt> <pier>")
    try:
        nombre = args[0]
        lm = float(args[1])
        t_val = float(args[2])
        fc = float(args[3])
        fy = float(args[4])
        fyt = float(args[5])
        pier_name = args[6]
    except ValueError:
        raise InvalidInput("Parametros numericos invalidos.")

    clear_table_cache()

    # Filtrar Pier Forces (identico a Muros_Estructurales)
    df, pier_f = _filtrar_pier_forces(pier_name)

    # ── TABLA 1: Solicitaciones importadas (igual que referencia: Piso, Placa, Combinación, Pu, V2, M3, V3, M2, T) ──
    tabla1_cols = [
        "Piso",
        "Placa",
        "Combinación de Carga",
        "Pu (Tn)",
        "V2 (Tn)",
        "M3 (Tn·m)",
        "V3 (Tn)",
        "M2 (Tn·m)",
        "T (Tn·m)",
    ]
    tabla1_rows = []
    for _, row in df.iterrows():
        tabla1_rows.append(
            {
                "Piso": str(row["Story"]),
                "Placa": pier_f,
                "Combinación de Carga": str(row["Output Case"]),
                "Pu (Tn)": round(float(row["P"]), 2),
                "V2 (Tn)": round(float(row["V2"]), 2),
                "M3 (Tn·m)": round(float(row["M3"]), 2),
                "V3 (Tn)": round(float(row["V3"]), 2),
                "M2 (Tn·m)": round(float(row["M2"]), 2),
                "T (Tn·m)": round(float(row["T"]), 2),
            }
        )
    tabla1 = format_table(tabla1_rows, columns=tabla1_cols)

    # ── Leer Story Definitions ──
    alturas, elevaciones = _leer_story_definitions()

    # ── Envolvente por piso ──
    pisos_raw = _envolvente_por_piso(df, nombre, alturas, elevaciones)

    # ── Guardar definicion y pisos ──
    row_def = {"nombre": nombre, "lm": lm, "t": t_val, "fc": fc, "fy": fy, "fyt": fyt}
    defs = read_csv(pp, "muros_def")
    idx_d = next((i for i, r in enumerate(defs) if r.get("nombre") == nombre), None)
    if idx_d is not None:
        defs[idx_d] = row_def
    else:
        defs.append(row_def)
    write_csv(pp, defs, "muros_def", _DEF_FIELDS)

    all_pisos = [r for r in read_csv(pp, "muros_pisos") if r.get("muro") != nombre]
    all_pisos.extend(pisos_raw)
    write_csv(pp, all_pisos, "muros_pisos", _PISOS_FIELDS)

    # ── Salida ──
    n_combos = len(df)
    n_pisos = len(pisos_raw)
    lines = [
        f"Importado desde ETABS: Pier '{pier_f}'",
        f"  Filtros: Location=Top/Bottom, Combos=1.4CM+1.7CV / 1.25(CM+CV)+SX/SY / 0.9CM+SX/SY",
        f"  Registros: {n_combos} combinaciones en {n_pisos} pisos",
        f"  Muro '{nombre}': lm={lm} cm, t={t_val} cm, f'c={fc}, fy={fy}, fyt={fyt}",
        "",
        "=" * 70,
        "  TABLA 1: SOLICITACIONES IMPORTADAS DESDE ETABS",
        "=" * 70,
        "",
        tabla1,
        "",
        "=" * 70,
        "  FILA DE REFERENCIA POR PISO (mayor |M3|; P,V2,M3 de la misma fila)",
        "=" * 70,
        "",
    ]
    for i, p in enumerate(pisos_raw):
        p["N"] = str(i + 1)
    lines.append(format_table(pisos_raw, columns=["N", "piso", "hm", "Pu", "Vu", "Mu"]))
    lines += [
        "",
        "Siguiente paso: cas muro multi " + nombre + " [DEFORMACION|ESFUERZO] [delta_u] [joint_Av] [R]",
    ]
    return "\n".join(lines)
