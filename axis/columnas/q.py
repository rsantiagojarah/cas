"""Índice Q por piso y dirección; las ausencias no se clasifican como arriostramiento."""
from axis.columnas.validation import number, pending


def compute_q_table(forces, drifts, heights, r_x=8.0, r_y=8.0):
    stories = sorted({r.get("Story", r.get("Name", "")) for r in [*forces, *heights, *drifts]})
    height_map = {r.get("Story", r.get("Name")): r.get("Height") for r in heights}
    results = []
    for story in stories:
        for direction, factor, drift_case, shear in (("X", r_x, "SPX", "VX"), ("Y", r_y, "SPY", "VY")):
            result = {"Story": story, "Direction": direction, "Selected_Case": "", "Pu": None, "Vus": None,
                      "Drift_R": None, "he": None, "Delta_o": None, "Q": None, "Classification": "SIN VERIFICAR",
                      "Estado": "VERIFICADO", "Motivo": ""}
            try:
                height = number(height_map.get(story), "Altura de piso", positive=True)
                r = number(factor, "R", positive=True)
                values = [abs(number(row.get("Drift"), "Drift")) for row in drifts
                          if row.get("Story") == story and str(row.get("Output_Case", "")).upper() == drift_case]
                if not values:
                    raise ValueError(f"Falta deriva {drift_case} para {story}.")
                drift = max(values) * 0.75 * r
                selected = _calc_q_direction(forces, story, direction, drift, height, shear)
                if selected is None:
                    raise ValueError("Faltan fuerzas de piso con cortante no nulo para esta dirección.")
                result.update(selected)
            except (ValueError, TypeError, KeyError) as exc:
                result.update(pending(exc))
            results.append(result)
    return results


def _calc_q_direction(forces, story, direction, drift_r, he, col_v):
    candidates = []
    token = "SX" if direction == "X" else "SY"
    for row in forces:
        if row.get("Story") != story or token not in str(row.get("Output_Case", "")).upper():
            continue
        p, v = abs(number(row.get("P"), "P de piso")), abs(number(row.get(col_v), col_v))
        if v > 0:
            candidates.append((p * drift_r / v, row, p, v))
    if not candidates:
        return None
    q, row, p, v = max(candidates, key=lambda item: item[0])
    return {"Story": story, "Direction": direction, "Selected_Case": row["Output_Case"], "Pu": p, "Vus": v,
            "Drift_R": drift_r, "he": he, "Delta_o": drift_r * he, "Q": q,
            "Classification": "Arriostrado" if q <= 0.06 else "No arriostrado"}
