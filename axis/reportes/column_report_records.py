"""Selección y referencias de presentación; no calcula capacidades ni dictámenes."""
import math
from collections import defaultdict

from axis.columnas.validation import key


PREFIXES = dict(props="PRO", q="Q", esbeltez="ESB", segundo_orden="SO", cm="CM", bd="BD", delta="DEL",
                esfuerzos_finales="FIN", momentos_nominales="MN", estados_sismicos="SIS", verificacion_pm="PM", resumen_pm="RES")


def finite(value, default=-math.inf):
    try:
        result = float(value)
        return default if math.isnan(result) else result
    except (ValueError, TypeError):
        return default


def referenced(data, stage):
    prefix = PREFIXES.get(stage, stage)
    return [dict(row, Ref=f"{prefix}-{index:05}") for index, row in enumerate(data["tables"].get(stage, []), 1)]


def grouped(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[key(row)].append(row)
    return groups


def worst_rows(rows, scores):
    """Cada máximo conserva su fila completa. Los ejes nunca se fusionan entre casos."""
    selected = []
    for group in grouped(rows).values():
        for score in scores:
            row = max(group, key=score)
            if row not in selected:
                selected.append(row)
    return selected


def identity(row):
    return (*key(row), str(row.get("Output_Case", row.get("Load_Case", ""))),
            str(row.get("Step_Type", "")).upper(), str(row.get("Step_Number", "")), str(row.get("Station", "")))


def pm_governing(data):
    return worst_rows(referenced(data, "verificacion_pm"),
                      [lambda r: (r.get("Estado") == "NO CUMPLE", finite(r.get("Ratio")), r.get("Estado") == "SIN VERIFICAR")])


def matched_stage(data, stage, governing):
    """Selecciona filas del caso gobernante P-M; conserva también las filas sin correspondencia."""
    targets = {key(row): row for row in governing}
    result = []
    for column, rows in grouped(referenced(data, stage)).items():
        target = targets.get(column)
        if target is None:
            result.append(rows[0])
            continue
        match = [r for r in rows if identity(r)[2] == identity(target)[2]
                 and (not r.get("Step_Type") or identity(r)[3] == identity(target)[3])
                 and ("Step_Number" not in r or identity(r)[4] == identity(target)[4])
                 and ("Station" not in r or identity(r)[5] == identity(target)[5])]
        result.extend(match or rows[:1])
    return result


def state_of(rows):
    states = {row.get("Estado", "SIN VERIFICAR") for row in rows}
    if "NO CUMPLE" in states:
        return "NO CUMPLE"
    if not rows or "SIN VERIFICAR" in states:
        return "SIN VERIFICAR"
    return "VERIFICADO"


def case_names(data):
    names = list(data.get("inputs", {}).get("import", {}).get("combinations", []))
    for rows in data["tables"].values():
        for row in rows:
            name = row.get("Output_Case", row.get("Load_Case", row.get("Selected_Case", "")))
            if name and name not in names:
                names.append(name)
    return {name: f"C{index:02}" for index, name in enumerate(names, 1)}


def display(value, field=""):
    if value is None or value == "":
        return "—"
    if isinstance(value, bool):
        return "Sí" if value else "No"
    numeric = {"k", "lu", "r", "I", "Ix", "Iy", "Ag", "Ec", "Bd", "fc", "fy", "h2", "h3", "Pu", "P",
               "Vus", "Q", "Drift_R", "Station", "Ratio", "Ratio_Max", "Cap_Ultima", "Pu_total_tf", "Pu_sost_tf",
               "(k*lu)/r", "34-12(M1/M2)"}
    if isinstance(value, str) and (field in numeric or
                                  field.startswith(("M1_", "M2", "M3", "Mn", "Cm_", "Delta_", "EI_", "Pc_", "ETABS_M"))):
        try:
            value = float(value)
        except ValueError:
            pass
    if isinstance(value, (int, float)):
        if field in ("Cantidad", "Filas", "Punto", "Angulos", "Estaciones"):
            return str(value)
        if math.isinf(value):
            return "∞" if value > 0 else "−∞"
        decimals = 4 if any(s in field for s in ("Ratio", "Q", "Drift", "Cm", "Delta", "Bd")) else 2
        return f"{value:.{decimals}f}"
    return str(value)
