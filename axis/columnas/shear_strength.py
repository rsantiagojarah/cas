"""Resistencia por cortante E.060 11: ecuaciones SI con conversión explícita a tf y cm."""
import math
from axis.columnas.validation import number


KGF_CM2_TO_MPA = .0980665
TF_TO_N = 9806.65
PHI = .85


def shear_strength(fc, fyt, area, width, depth, pressure, *, zero_concrete=False):
    fc = number(fc, "f'c", positive=True) * KGF_CM2_TO_MPA
    fy = min(number(fyt, "fyt", positive=True) * KGF_CM2_TO_MPA, 420)
    area = number(area, "Ag", positive=True) * 100
    width = number(width, "bw", positive=True) * 10
    depth = number(depth, "d", positive=True) * 10
    pressure = number(pressure, "P ETABS")
    root = min(math.sqrt(fc), 8.3)
    compression = max(0, -pressure) * TF_TO_N
    vc = 0 if zero_concrete or pressure > 0 else .17 * root * (1 + compression / (14 * area)) * width * depth
    minimum = max(.062 * root, .35) * width / fy / 10
    return dict(Vc=vc / TF_TO_N, Vs_Max=.66 * root * width * depth / TF_TO_N,
                Vs_Spacing_Threshold=.33 * root * width * depth / TF_TO_N,
                Av_s_Min=minimum, fyt_Used=fy / KGF_CM2_TO_MPA, fc_MPa=fc, Phi=PHI,
                fc_kg_cm2=fc / KGF_CM2_TO_MPA, Root_fc_MPa=root, Fyt_MPa=fy,
                Bw_mm=width, Depth_mm=depth, Ag_mm2=area, Nu_N=compression,
                Vc_Rule="Vc=0 adoptado" if zero_concrete else "11.3.1.3" if pressure > 0 else "11.3.1.2",
                Concrete_Factor=0 if zero_concrete or pressure > 0 else 1 + compression / (14 * area))


def required_steel(vu, strength, depth):
    required = max(0, number(vu, "Vu", nonnegative=True) / PHI - strength["Vc"])
    av_s = required * 1000 / (strength["fyt_Used"] * number(depth, "d", positive=True))
    minimum = strength["Av_s_Min"] if vu > .5 * PHI * strength["Vc"] else 0
    return dict(Vs_Required=required, Av_s_Shear=av_s, Av_s_Required=max(av_s, minimum),
                Section_Passes=required <= strength["Vs_Max"] * (1 + 1e-10))


def provided_strength(area_tie, spacing, depth, strength):
    vs = number(area_tie, "Av", positive=True) * strength["fyt_Used"] * depth / spacing / 1000
    # 11.5.7.9 limita la resistencia que se puede acreditar, no prohíbe acero excedente.
    vn = strength["Vc"] + min(vs, strength["Vs_Max"])
    return dict(Vs=vs, Vs_Credited=min(vs, strength["Vs_Max"]), Phi_Vn=PHI * vn)


def torsion_screen(rows, geometry, fc):
    """11.6.1(c): comprueba si se permite el diseño independiente de cortante."""
    root = min(math.sqrt(number(fc, "f'c", positive=True)*KGF_CM2_TO_MPA), 8.3)
    area = geometry["Ag"]*100
    perimeter = 20*(geometry["h2"]+geometry["h3"])
    records = []
    for row in rows:
        pressure = number(row.get("P"), "P")
        torsion = abs(number(row.get("T"), "T para comprobar 11.6.1"))
        axial_factor = math.sqrt(max(0, 1-pressure*TF_TO_N/(.33*root*area)))
        limit = PHI*.083*root*area**2/perimeter*axial_factor/(TF_TO_N*1000)
        records.append(dict(case=row.get("Output_Case"), step=row.get("Step_Type"), station=row.get("Station"),
                            T=torsion, Limit=limit, negligible=torsion <= limit))
    return dict(passes=all(row["negligible"] for row in records), checks=records, rule="11.6.1(c)")
