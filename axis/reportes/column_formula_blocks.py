"""Expresiones generales y sustituciones de filas persistidas, agrupadas por cálculo."""
import re

from axis.reportes.column_report_audit import number_text
from axis.reportes.column_report_review import engineering_text, value_text
from axis.reportes.column_calculation_blocks import add_calculation_block


FORMULAS = {
    "Q": ("Estabilidad de entrepiso", "Q=ΣPu·(Δ/he)/Vus"),
    "r": ("Radio de giro", "r=√(Ig/Ag)"),
    "λ": ("Esbeltez de la columna", "λ=k·lu/r"),
    "omision": ("Límite para omitir segundo orden", "λ_lim=min[34−12(M1/M2),40]"),
    "Cm": ("Factor de distribución de momentos", "Cm=max[0.4,0.6+0.4(M1/M2)]"),
    "βd": ("Fracción de carga axial sostenida", "βd=Pu,sost/Pu,total"),
    "EI": ("Rigidez efectiva", "EI=0.4EcIg/(1+βd)"),
    "Pc": ("Carga crítica de pandeo", "Pc=π²·EI/(k·lu)²"),
    "δ": ("Magnificación de momentos", "δ=max[1,Cm/(1−Pu/(0.75Pc))]"),
    "Mmín": ("Momento mínimo de diseño", "Mmín=Pu·(0.015+0.03h)"),
}


def family_of(label):
    if label.startswith("Límite para omitir"):
        return "omision"
    return next((name for name in FORMULAS if label.startswith(name)), "Mmín" if label.startswith("Momento mínimo") else None)


def general_formula(family, expression, *, control=False):
    title, formula = FORMULAS[family]
    if family == "Cm" and "max[" not in expression:
        formula = "Cm=1"
    if control and family == "λ":
        formula = "r=√(Ig/Ag); λ=k·lu/r"
    if control and family == "Mmín":
        formula = "Mmín·δ=max(0,−P)·e_min·δ"
    return title, formula


def operation_result(item, label, family):
    axis = next((axis for axis in ("X", "Y") if re.search(r" " + axis + r"(?:\s*\[|$)", label)), "")
    order, delta = item["orders"].get(axis, {}), item["delta"]
    if family == "βd":
        value = item["bd"].get("Bd", delta.get("Bd", item["property"].get("Bd")))
    elif family in ("r", "λ", "omision"):
        value = order.get({"r": "r", "λ": "(k*lu)/r", "omision": "34-12(M1/M2)"}[family])
    elif family == "Mmín":
        moment = "M3" if "M3" in label else "M2"
        return f"excentricidad mínima {moment} = {value_text(delta.get('Min_Ecc_' + moment + '_m'))} m"
    else:
        value = delta.get({"δ": "Delta", "Cm": "Cm", "EI": "EI", "Pc": "Pc"}[family] + "_" + axis)
    return f"{label} = {engineering_text(value)}"


def add_case_blocks(document, item):
    document.add_heading("Parámetros y resultados — desarrollo numérico", level=3)
    groups = {}
    for row in item["equations"]:
        operation, expression = row["Operacion"], row["Sustitucion"]
        family = family_of(operation)
        if family is None:
            continue
        title, formula = general_formula(family, expression)
        group = groups.setdefault((title, formula), dict(substitutions=[], results=[]))
        group["substitutions"].append(dict(label=operation, operation=operation, expression=expression))
        group["results"].append(operation_result(item, operation, family))
    for (title, formula), group in groups.items():
        reference = "RNE E.060, art. 10.12.3.2" if title == FORMULAS["Mmín"][0] else "RNE E.060"
        add_calculation_block(document, title, formula, group["substitutions"], "; ".join(group["results"]) + ".", reference=reference)


def add_governing_blocks(document, rows):
    document.add_heading("Desarrollo de los controles gobernantes", level=2)
    groups = {}
    for row in rows:
        family = family_of(row["Control"])
        if family is None:
            continue
        title, formula = general_formula(family, row["Desarrollo"], control=True)
        group = groups.setdefault((title, formula), dict(substitutions=[], results=[]))
        location = f"{row['Control']}. Piso: {row.get('Story')}; columna: {row.get('Unique_Name')}"
        if row.get("Combinacion"):
            location += "; " + row["Combinacion"]
        group["substitutions"].append(dict(label=location, operation=row["Control"], expression=row["Desarrollo"]))
        group["results"].append(f"{row['Control']} = {value_text(row.get('Valor'))}")
    for (title, formula), group in groups.items():
        add_calculation_block(document, title, formula, group["substitutions"], "; ".join(group["results"]) + ".")


def add_q_blocks(document, rows):
    substitutions = [dict(label=row["Operacion"], operation=row["Operacion"], expression=row["Sustitucion"]) for row in rows]
    results = [row["Operacion"] + ": " + row["Sustitucion"].rsplit(";", 1)[-1].strip() for row in rows]
    if rows:
        title, formula = FORMULAS["Q"]
        add_calculation_block(document, title, formula, substitutions, "; ".join(results) + ".")


def add_radial_block(document, item, expression):
    source = item["source"]
    add_calculation_block(document, "Verificación de flexocompresión biaxial", "η=1/t; (Pu/η,M2/η,M3/η) pertenece a la superficie",
                          [dict(expression=expression)],
                          f"la hipótesis gobernante presenta η = {number_text(source.get('Ratio'))}: "
                          f"{source.get('Estado', 'SIN VERIFICAR')}.")
