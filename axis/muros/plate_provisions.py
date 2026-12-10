"""Acero adoptado y controles de disposición para cada alma efectiva."""

import math
from axis.muros.plate_status import check


def reinforcement(section, web, count):
    horizontal = web.get("horizontal")
    thickness = float(web["thickness_cm"])
    rh, spacing, layers = None, None, None
    if horizontal:
        diameter, spacing, layers = (float(horizontal[k]) for k in ("diameter_mm", "spacing_cm", "layers"))
        if not all(math.isfinite(x) and x > 0 for x in (diameter, spacing, layers)) or layers != int(layers):
            raise ValueError("Acero horizontal: diámetro, separación y capas inválidos.")
        rh = math.pi * (diameter / 10) ** 2 / 4 * layers / (thickness * spacing)
    handles = web.get("vertical_bar_handles")
    bars = [b for b in section.bars if b.tag in handles] if handles is not None else [b for b in section.bars if b.role == "web_bars"]
    if handles is not None and len(bars) != len(set(handles)):
        raise ValueError("Handles de acero vertical inexistentes o duplicados.")
    if handles is None and count > 1:
        bars = []
    area = float(web["length_cm"]) * thickness
    rv = sum(b.area for b in bars) / area if bars else None
    prefix = f"Alma {web['axis']}: "
    limit = min(3 * thickness, 40)
    checks = []
    if horizontal:
        checks += [check(prefix + "espaciamiento horizontal", spacing <= limit, spacing, limit, "cm"),
                   check(prefix + "dos cortinas horizontales", layers >= 2, layers, 2)]
    else:
        checks.append(check(prefix + "disposición horizontal", None,
                            note="Se entrega cantidad de acero; diámetro, separación y cortinas se detallan después."))
    if bars:
        axis = int(web["axis"])
        along = sorted(set(round(b.x if axis == 2 else b.y, 6) for b in bars))
        transverse = set(round(b.y if axis == 2 else b.x, 6) for b in bars)
        gap = max((b - a for a, b in zip(along, along[1:])), default=float(web["length_cm"]))
        checks += [check(prefix + "espaciamiento vertical", gap <= limit, gap, limit, "cm"),
                   check(prefix + "dos cortinas verticales", len(transverse) >= 2, len(transverse), 2)]
    else:
        checks.append(check(prefix + "disposición vertical", None, note="Sin barras distribuidas identificadas para esta alma."))
    return rh, rv, checks
