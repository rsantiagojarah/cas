"""Cadenas comprobables de filas persistidas; no ejecuta el motor estructural."""
import math

from axis.columnas.validation import key
from axis.reportes.column_report_records import finite, grouped, pm_governing


def number_text(value):
    number = finite(value, None)
    return f"{number:.7g}" if number is not None else "NO REGISTRADO"


def same_station(a, b):
    left, right = finite(a, None), finite(b, None)
    return abs(left - right) < 1e-8 if left is not None and right is not None else str(a) == str(b)


def case_name(row):
    return row.get("Output_Case", row.get("Load_Case", ""))


def matching(rows, target, *, station=True, envelope=False):
    candidates = [row for row in rows if key(row) == key(target) and case_name(row) == case_name(target)]
    if station:
        candidates = [row for row in candidates if same_station(row.get("Station"), target.get("Station"))]
    if not envelope:
        candidates = [row for row in candidates if str(row.get("Step_Type", "")).upper() == str(target.get("Step_Type", "")).upper()
                      and str(row.get("Step_Number", "")) == str(target.get("Step_Number", ""))]
    return candidates


def radial_result(row):
    """Despeje algebraico del ratio persistido; no vuelve a consultar la capacidad."""
    ratio = finite(row.get("Ratio"), None)
    if ratio is None or ratio <= 0 or not math.isfinite(ratio):
        return {}
    return dict(t=1 / ratio, P_radial=float(row["Pu"]) / ratio,
                M2_radial=float(row["M2"]) / ratio, M3_radial=float(row["M3"]) / ratio)


def equation_rows(prop, orders, delta, cm, bd):
    n = number_text
    equations = []
    if bd:
        equations.append(("βd", f"{n(bd.get('Pu_sost_tf'))}/{n(bd.get('Pu_total_tf'))} = {n(bd.get('Bd'))}"))
    elif prop.get("Bd") not in (None, ""):
        equations.append(("βd adoptado", n(prop["Bd"])))
    for direction, moment, depth, inertia in (("X", "M3", "h2", "Iy"), ("Y", "M2", "h3", "Ix")):
        order = orders.get(direction, {})
        if not order and not delta:
            continue
        radius = order.get("r")
        equations.extend([
            (f"r {direction} [cm]", f"√({n(order.get('I', prop.get(inertia)))}/{n(prop.get('Ag'))}) = {n(radius)}"),
            (f"λ {direction}", f"{n(order.get('k'))}×{n(order.get('lu'))}/{n(radius)} = {n(order.get('(k*lu)/r'))}; λ≤100 en compresión"),
            (f"Límite para omitir segundo orden {direction}",
             f"min[34−12×{n(order.get('M1/M2'))},40] = {n(order.get('34-12(M1/M2)'))}; "
             f"omitir: {order.get('Ignorar_2do_Orden', 'NO EVALUADO')}"),
        ])
        cm_value = delta.get(f"Cm_{direction}", cm.get(f"Cm_{direction}"))
        step = str(delta.get("Step_Type", "")).upper()
        zero = finite(cm.get(f"M1_{direction}"), None) == finite(cm.get(f"M2_{direction}"), None) == 0
        expression = "Envolvente Max/Min: Cm=1" if step in ("MAX", "MIN") else "Extremos nulos: Cm=1" if zero else (
            f"max[0.4, 0.6+0.4×({n(cm.get(f'M1_{direction}'))}/{n(cm.get(f'M2_{direction}'))})]")
        if order.get("Ignorar_2do_Orden") == "Si":
            expression = "Segundo orden despreciable: Cm=1"
        equations.append((f"Cm {direction}", f"{expression} = {n(cm_value)}"))
        if delta:
            height = finite(prop.get(depth), None)
            height_m = n(height / 100) if height is not None else "NO REGISTRADO"
            equations.extend([
                (f"EI {direction} [kgf·cm²]", f"0.4×{n(prop.get('Ec'))}×{n(prop.get(inertia))}/(1+{n(delta.get('Bd', prop.get('Bd')))})"
                 f" = {n(delta.get(f'EI_{direction}'))}"),
                (f"Pc {direction} [kgf]", f"π²×{n(delta.get(f'EI_{direction}'))}/({n(order.get('k'))}×{n(order.get('lu'))})²"
                 f" = {n(delta.get(f'Pc_{direction}'))}"),
                (f"δ {direction}", f"max[1,{n(cm_value)}/(1−{n(delta.get('Pu'))}/(0.75×{n(delta.get(f'Pc_{direction}'))}))]"
                 f"; δ adoptado = {n(delta.get(f'Delta_{direction}'))}"),
                (f"Momento mínimo {moment} [tf·m]", f"Mmín=Pu×(0.015+0.03×{height_m}) antes de δ; "
                 f"e mínima adoptada [m] = {n(delta.get(f'Min_Ecc_{moment}_m'))}"),
            ])
    return [dict(Operacion=label, Sustitucion=value) for label, value in equations]


def worked_cases(data):
    tables = data["tables"]
    assignment = {str(row["Unique_Name"]).upper(): row for row in data["inputs"].get("col_asignaciones", [])}
    props = {key(row): row for row in tables.get("props", [])}
    groups = {}
    for row in pm_governing(data):
        name = assignment.get(key(row)[1], {}).get("Diagrama_Ultimo", "Sin sección")
        score = (row.get("Estado") == "NO CUMPLE", finite(row.get("Ratio")))
        if name not in groups or score > groups[name][0]:
            groups[name] = (score, row)
    result = []
    for name, (_, target) in groups.items():
        envelope = str(target.get("Step_Type", "")).upper() in ("MAX", "MIN")
        raw = matching(data["inputs"].get("col_esfuerzos", []), target, envelope=envelope)
        final = matching(tables.get("esfuerzos_finales", []), target, envelope=envelope)
        deltas = matching(tables.get("delta", []), target)
        if not deltas:
            deltas = [r for r in tables.get("delta", []) if key(r) == key(target) and not case_name(r)]
        delta = deltas[0] if len(deltas) == 1 else {}
        bd_target = dict(target, Step_Type=delta.get("Governing_Step", target.get("Step_Type", "")))
        factors = matching(tables.get("bd", []), bd_target)
        bd = factors[0] if len(factors) == 1 else {}
        cms = matching(tables.get("cm", []), target, station=False, envelope=envelope)
        if not cms:
            cms = [r for r in tables.get("cm", []) if key(r) == key(target) and not case_name(r)]
        cm = cms[0] if len(cms) == 1 else {}
        orders = {r["Direction"]: r for r in tables.get("segundo_orden", []) if key(r) == key(target)}
        result.append(dict(section=name, source=target, property=props.get(key(target), {}), orders=orders,
                           assignment=assignment.get(key(target)[1], {}), raw=raw, final=final, delta=delta, bd=bd,
                           equations=equation_rows(props.get(key(target), {}), orders, delta, cm, bd), radial=radial_result(target)))
    return result


def governing_controls(data):
    """Máximos por control y eje, siempre conservando la identidad de su propia fila."""
    tables = data["tables"]
    rows = []
    selections = [("segundo_orden", "λ", "(k*lu)/r", None), ("cm", "Cm X (M3)", "Cm_X", 1),
                  ("cm", "Cm Y (M2)", "Cm_Y", 1), ("delta", "δ X (M3)", "Delta_X", None),
                  ("delta", "δ Y (M2)", "Delta_Y", None), ("esfuerzos_finales", "Mmín M2 [tf·m]", "M2_Min_tf_m", None),
                  ("esfuerzos_finales", "Mmín M3 [tf·m]", "M3_Min_tf_m", None)]
    for stage, label, field, limit in selections:
        candidates = tables.get(stage, [])
        sets = [[r for r in candidates if r.get("Direction") == direction] for direction in ("X", "Y")] if stage == "segundo_orden" else [candidates]
        for group in sets:
            if not group:
                continue
            row = max(group, key=lambda r: finite(r.get(field)))
            direction = row.get("Direction", "")
            rows.append(dict(Control=(label + " " + direction).strip(), Story=row.get("Story"), Unique_Name=row.get("Unique_Name"),
                             Caso=case_name(row), Station=row.get("Station"), Paso=row.get("Step_Type"),
                             Valor=row.get(field), Limite=limit, Estado=row.get("Estado", "VERIFICADO"),
                             Desarrollo=control_substitution(data, row, stage, field)))
    return rows


def control_substitution(data, row, stage, field):
    n = number_text
    props = [p for p in data["tables"].get("props", []) if key(p) == key(row)]
    prop = props[0] if len(props) == 1 else {}
    if stage == "segundo_orden":
        return (f"r=√({n(row.get('I'))}/{n(prop.get('Ag'))})={n(row.get('r'))} cm; "
                f"λ={n(row.get('k'))}×{n(row.get('lu'))}/{n(row.get('r'))}={n(row.get(field))}; "
                f"límite de omisión={n(row.get('34-12(M1/M2)'))}; límite en compresión=100")
    direction = "X" if field in ("Delta_X", "Cm_X", "M3_Min_tf_m") else "Y"
    orders = {r["Direction"]: r for r in data["tables"].get("segundo_orden", []) if key(r) == key(row)}
    if stage == "cm":
        selected = equation_rows(prop, orders, {}, row, {})
        return next((r["Sustitucion"] for r in selected if r["Operacion"] == f"Cm {direction}"), "NO REGISTRADO")
    if stage == "delta":
        return (f"βd={n(row.get('Bd', prop.get('Bd')))}; EI={n(row.get(f'EI_{direction}'))} kgf·cm²; "
                f"Pc={n(row.get(f'Pc_{direction}'))} kgf; Cm={n(row.get(f'Cm_{direction}'))}; "
                f"δ=max[1,Cm/(1−{n(row.get('Pu'))}/(0.75Pc))]={n(row.get(field))}")
    component, depth = ("M3", "h2") if direction == "X" else ("M2", "h3")
    deltas = matching(data["tables"].get("delta", []), row)
    factor = deltas[0] if len(deltas) == 1 else {}
    return (f"P={n(row.get('P'))} tf; {depth}={n(prop.get(depth))} cm; δ={n(factor.get(f'Delta_{direction}'))}; "
            f"Mmín,{component}·δ=max(0,−P)×e_min×δ={n(row.get(field))} tf·m; "
            f"e_min={n(factor.get(f'Min_Ecc_{component}_m'))} m")
