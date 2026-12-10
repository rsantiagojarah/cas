"""Carga axial explícita para toda sección; 14.5.2 solo como auxiliar aplicable."""

import math
import numpy as np
from axis.muros.plate_status import check
from axis.muros.models import WallGeometry, WallMaterials
from axis.muros.checks import compression_capacity


def axial_checks(engine, force, settings, bounds=None):
    p = float(force["P"])
    lower, upper = (bounds["ranges"]["P"] if bounds and bounds.get("complete") else (p, p))
    known = bounds is None or bounds.get("complete", False)
    cap, tension = engine.axial_cap, 0.90 * engine.pt
    ok = lower >= -cap - 1e-8 and upper <= tension + 1e-8
    checks = [check("Dominio axial de diseño", ok if known else None, [lower, upper] if known else None, [-cap, tension], "tf",
                    "Límite axial necesario; la aprobación con momentos requiere además interacción PMM.")]
    detail = dict(p_min_tf=lower if known else None, p_max_tf=upper if known else None,
                  compression_capacity_tf=cap, tension_capacity_tf=tension, method="10.3 y 21.9.6.1")
    regions = engine.section.regions
    points = engine.vertices
    widths = np.ptp(points, axis=0)
    rectangular = len(regions) == 1 and not regions[0][1] and math.isclose(
        engine.properties["area_cm2"], float(np.prod(widths)), rel_tol=1e-8
    )
    auxiliary = dict(applicable=False, note="14.5.2: requiere sección rectangular maciza y resultante en el tercio central.")
    webs = settings.get("webs", [])
    if rectangular and len(webs) == 1 and known and upper < 0:
        web = webs[0]
        moment_key = "M2" if int(web["axis"]) == 2 else "M3"
        moment = max(abs(v) for v in bounds["ranges"][moment_key]) if bounds else abs(float(force[moment_key]))
        eccentricity = moment * 100 / abs(upper)
        if eccentricity <= float(web["thickness_cm"]) / 6:
            geo = WallGeometry(settings["height_cm"], web["length_cm"], web["thickness_cm"])
            mat = WallMaterials(engine.section.fc, engine.section.fy, engine.section.fy)
            k = float(settings.get("k_buckling", 1))
            capacity = compression_capacity(geo, mat, k) / 1000
            auxiliary = dict(applicable=True, p_tf=-lower, capacity_tf=capacity, k=k, height_cm=geo.hm,
                             thickness_cm=geo.t, area_cm2=geo.Acw, eccentricity_cm=eccentricity)
            checks.append(check("Compresión auxiliar 14.5.2", -lower <= capacity, -lower, capacity, "tf",
                                "Comprobación auxiliar; no sustituye el diseño a flexocompresión del capítulo 10."))
    detail["empirical"] = auxiliary
    return checks, detail
