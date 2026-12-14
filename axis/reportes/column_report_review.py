"""Proyecciones de lectura: filas guardadas, unidades y casos de la memoria Word."""
import math
from axis.reportes.column_report_records import finite, state_of
from axis.reportes.column_report_sections import table


def percent_text(value):
    number = finite(value, None)
    return f"{100 * number:.5g}" if number is not None else "NO REGISTRADO"


def value_text(value):
    number = finite(value, None)
    if number is None:
        return str(value) if value not in (None, "") else "NO REGISTRADO"
    if number and abs(number) < .001:
        return f"{number:.6g}"
    return f"{number:,.4f}".rstrip("0").rstrip(".")


def engineering_text(value):
    """Notación científica legible para magnitudes grandes; conserva seis cifras."""
    number = finite(value, None)
    if number is None or not math.isfinite(number):
        return value_text(value) if number is None else "NO REGISTRADO"
    if abs(number) < 1e6:
        return value_text(value)
    mantissa, exponent = f"{number:.5e}".split("e")
    superscript = str(int(exponent)).translate(str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻"))
    return mantissa.rstrip("0").rstrip(".") + " × 10" + superscript


def case_parameters(item):
    """Valores de la misma cadena guardada; no calcula rigidez, capacidad ni δ."""
    delta, prop, orders = item["delta"], item["property"], item["orders"]
    fields = [("k", "—", "order", "k"), ("Longitud no arriostrada", "cm", "order", "lu"),
              ("Inercia de flexión", "cm⁴", "order", "I"), ("Radio de giro", "cm", "order", "r"),
              ("Esbeltez λ", "—", "order", "(k*lu)/r"), ("Límite de omisión", "—", "order", "34-12(M1/M2)"),
              ("Omitir segundo orden", "—", "order", "Ignorar_2do_Orden"),
              ("Cm", "—", "delta", "Cm"), ("EI", "kgf·cm²", "delta", "EI"),
              ("Pc", "kgf", "delta", "Pc"), ("δ adoptado", "—", "delta", "Delta"),
              ("Excentricidad mínima", "m", "minimum", "")]
    rows = []
    for label, unit, origin, field in fields:
        row = dict(Parametro=label, Unidad=unit)
        for direction, moment in (("X", "M3"), ("Y", "M2")):
            value = (orders.get(direction, {}).get(field) if origin == "order" else
                     delta.get(f"{field}_{direction}") if origin == "delta" else delta.get(f"Min_Ecc_{moment}_m"))
            row[direction] = value_text(value)
        rows.append(row)
    rows.insert(0, dict(Parametro="Área bruta", Unidad="cm²", X=value_text(prop.get("Ag")), Y=value_text(prop.get("Ag"))))
    return table("Parámetros de estabilidad y magnificación", rows,
                 (("Parametro", "Magnitud"), ("Unidad", "Unidad"), ("X", "X — M3"), ("Y", "Y — M2")))


def ordered_cases(cases):
    return sorted(cases, key=lambda item: (item["source"].get("Estado") == "NO CUMPLE",
                                           finite(item["source"].get("Ratio"))), reverse=True)


def full_development(item, primary):
    return item is primary or item["source"].get("Estado") != "CUMPLE"


def demand_matrix(body):
    """Demanda, capacidad y dictamen se mantienen en la misma fila gobernante."""
    rows = []
    for source in body["matrices"][0]["rows"]:
        case = source.get("Caso", "").replace("\n", " ")
        if source.get("Station") is not None:
            case += "\ns=" + value_text(source["Station"]) + " m"
        rows.append(dict(source, Elemento=f"{source['Story']}\n{source['Unique_Name']} · {source.get('Tipo') or '—'}", Caso=case))
    result = table("5.2 Demanda gobernante y resistencia en ejes CAD", rows,
                   (("Elemento", "Piso / columna\nTipo"), ("Caso", "Comb. / paso\nEstación"),
                    ("Pu", "Pu\n[tf]"), ("M2", "M2\n[tf·m]"), ("M3", "M3\n[tf·m]"),
                    ("Cap_Ultima", "M a Pu cte.\n[tf·m]"), ("Ratio", "η radial\n≤ 1"), ("Estado", "Resultado")))
    result["widths"] = [1.35, 1.35, .7, .7, .7, .9, .65, 1.15]
    return result


def stability_matrix(body):
    groups = {}
    for source in body["matrices"][2]["rows"]:
        key = (source["Story"], source["Unique_Name"])
        groups.setdefault(key, {})[source["Eje"][0]] = source
    rows = []
    for (story, name), directions in groups.items():
        record = dict(Story=story, Unique_Name=name, Elemento=f"{story}\n{name}", Estado=state_of(list(directions.values())))
        for direction in ("X", "Y"):
            source = directions.get(direction, {})
            record["Lambda_" + direction] = source.get("Lambda")
            station = "s=" + value_text(source["Station"]) + " m" if source.get("Station") is not None else "s: NO REGISTRADO"
            record["Delta_" + direction] = (value_text(source.get("Delta")) + "\n" +
                                            (source.get("Caso") or "NO REGISTRADO") + "; " + station)
        if len(directions) != 2:
            record["Estado"] = "NO REGISTRADO"
        rows.append(record)
    result = table("5.3 Esbeltez y magnificación por columna", rows,
                   (("Elemento", "Piso / columna"), ("Lambda_X", "λ X"), ("Lambda_Y", "λ Y"),
                    ("Delta_X", "δ X — M3\nCaso y estación"), ("Delta_Y", "δ Y — M2\nCaso y estación"), ("Estado", "Resultado")))
    result["widths"] = [1.1, .65, .65, 1.85, 1.85, 1.15]
    return result


def precision_table(item):
    checks = item["source"].get("Fibers", {}).get("checks", [])
    rows = [dict(row, demand=percent_text(row.get("demand")), capacity=percent_text(row.get("capacity")),
                 Resultado="VERIFICADO" if row.get("ok") else "SIN VERIFICAR") for row in checks]
    return table("Precisión de la consulta gobernante", rows,
                 (("name", "Control"), ("demand", "Error estimado [%]"),
                  ("capacity", "Tolerancia [%]"), ("Resultado", "Resultado")))
