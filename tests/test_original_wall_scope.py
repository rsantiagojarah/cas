"""El flujo por fibras conserva diseño por cantidades y las combinaciones de ETABS."""

import copy
from types import SimpleNamespace
import pytest
from axis.muros.design_envelope import evaluate_design_envelope
from axis.muros.plate_cases import boundary_checks
from axis.muros.plate_boundaries import global_boundaries
from axis.muros.plate_status import check
from axis.muros.shear import design_shear
from axis.muros.plate_webs import verify_webs
from axis.muros.models import WallGeometry, WallMaterials, WallLoads, Reinforcement, FlexureResult
from axis.sections.models import Section, Bar
from axis.sections.fibers import FiberSection
from axis.muros.plate_boundaries import stress_continuity
from axis.application.plate_design import design_plates
import pandas as pd


def data():
    outline = ((-60, -12.5), (60, -12.5), (60, 12.5), (-60, 12.5))
    bars = tuple(Bar(x, y, 1.6, str((x, y)), "web_bars") for x in (-55, -30, 0, 30, 55) for y in (-8, 8))
    section = Section("S", ((outline, ()),), bars, 210, 4200)
    settings = dict(height_cm=300, remaining_height_cm=600, total_height_cm=600, reinforcement_mode="design", R=7,
                    webs=[dict(axis=2, length_cm=120, thickness_cm=25)])
    force = dict(P=-20, V2=20, V3=0, M2=0, M3=30, T=0, Location="Bottom", **{"Output Case": "SX", "Step Type": "Max"})
    return section, settings, force


def test_spectral_design_checks_mixed_extremes_without_fabricating_a_time_state():
    section, settings, force = data()
    bounds = dict(complete=True, ranges=dict(P=[-60, -10], M2=[0, 0], M3=[-40, 30], V2=[-25, 20], V3=[0, 0]))
    before = copy.deepcopy((force, bounds))
    evaluated = []

    def evaluate(engine, vector, *args):
        evaluated.append(dict(vector))
        ok = not (vector["P"] == -10 and vector["M3"] == -40)
        return dict(force=vector, checks=[check("Interacción PMM", ok)], state="CUMPLE" if ok else "NO CUMPLE",
                    radial_ratio=0.5 if ok else 1.2, boundary={}, webs=[])

    result = evaluate_design_envelope(None, force, settings, None, {}, None, bounds, evaluate)
    assert {(row["P"], row["M3"]) for row in evaluated} == {(-60, -40), (-60, 30), (-10, -40), (-10, 30)}
    assert {row["V2"] for row in evaluated} == {-25}
    assert result["state"] == "NO CUMPLE" and result["radial_ratio"] == 1.2
    assert result["design_force"]["P"] == -10 and result["design_force"]["M3"] == -40
    assert result["envelope_design"]["simultaneous"] is False
    assert (force, bounds) == before and result["force"] == force


def test_three_dimensional_envelope_evaluates_eight_design_vectors():
    _, settings, force = data()
    bounds = dict(complete=True, ranges=dict(P=[-60, -10], M2=[-5, 7], M3=[-40, 30], V2=[-25, 20], V3=[-3, 2]))
    def evaluate(engine, vector, *args):
        return dict(force=vector, checks=[check("Interacción PMM", True)], radial_ratio=.5, boundary={}, webs=[])
    result = evaluate_design_envelope(None, force, settings, None, {}, None, bounds, evaluate)
    assert result["envelope_design"]["evaluations"] == 8
    assert len({(r["force"]["P"], r["force"]["M2"], r["force"]["M3"]) for r in result["design_cases"]}) == 8
    with pytest.raises(ValueError, match="Faltan extremos"):
        evaluate_design_envelope(None, force, settings, None, {}, None, {"complete": False}, evaluate)


def test_required_steel_and_shear_still_use_the_original_design_function():
    section, settings, force = data()
    checks, rows = verify_webs(section, force, settings, 60, 3000)
    expected, steel = design_shear(WallGeometry(300, 120, 25), WallMaterials(210, 4200, 4200),
                                   WallLoads(-20000, 20000, 3000000), Reinforcement(.0025, 0),
                                   FlexureResult(6000000, 3000000, True), R=7, vu_cap_demand=40000,
                                   hm_for_Vc=600, vu_for_min_steel=20000)
    assert rows[0]["Vu_capacity_kg"] == expected.Vu_cap
    assert rows[0]["Vc_kg"] == expected.Vc
    assert rows[0]["rho_h_required"] == steel.rho_h
    assert not any(c["name"].endswith("disposición horizontal") for c in checks)
    settings["capacity_active_axes"] = {2: False}
    _, above = verify_webs(section, force, settings, 60, 3000)
    assert above[0]["factor_capacity"] == 1 and above[0]["Vu_capacity_kg"] == 20000
    assert above[0]["factor_capacity_unrestricted"] == 2


def test_quantity_design_dimensions_borders_without_demanding_adopted_detail():
    section, settings, force = data()
    nominal = dict(c_cm=30, normal_angle_deg=0)
    checks, boundary = boundary_checks(FiberSection(section, 20), force, settings, nominal)
    assert boundary["requires"] and boundary["designed_length_cm"] == 18
    assert all(c["state"] == "CUMPLE" for c in checks)
    assert boundary["provided_length_cm"] is None
    assert boundary["length_c_half_cm"] == 15 and boundary["length_c_minus_depth_cm"] == 18
    story = dict(name="L", height_cm=300, settings=settings, checks=[], cases=[dict(boundary=boundary, force=force, checks=checks)])
    global_boundaries(dict(stories=[story]))
    assert next(c for c in story["checks"] if c["name"] == "Extensión vertical del borde")["state"] == "CUMPLE"
    assert "boundary" not in settings
    settings["reinforcement_mode"] = "verify"
    checks, _ = boundary_checks(FiberSection(section, 20), force, settings, nominal)
    assert any(c["state"] == "SIN VERIFICAR" for c in checks)


def test_original_bottom_filter_retains_top_as_reference_without_requiring_it(monkeypatch):
    _, settings, force = data()
    floor = dict(name="Level", section="S", height_cm=300, elevation_cm=300)
    wall = dict(pier="W", stories=[floor], checks=settings,
                axes=dict(confirmed=True, rotation_deg=0, d2_m=0, d3_m=0))
    config = dict(sections={"S": {}}, combinations=["SX"], walls=[wall])
    base = {**force, "Story": "Level", "Pier": "W", "Step Type": ""}
    received = []
    def calculate(engine, vector, *args):
        received.append(dict(vector))
        return dict(force=vector, checks=[check("Interacción PMM", True)], state="CUMPLE", boundary={}, webs=[])
    monkeypatch.setattr("axis.application.plate_design.verify_case", calculate)
    records = [{**base, "Location": location} for location in ("Top", "Bottom")]
    before = copy.deepcopy(records)
    bundles = {"S": dict(engine=None, surface=None, capacity_cache={})}
    result = design_plates(config, pd.DataFrame(records), dict(kind="csv"), bundles)[0]
    assert [r["Location"] for r in received] == ["Bottom"]
    assert result["stories"][0]["cases"][0]["state"] == "REFERENCIA"
    assert result["stories"][0]["cases"][1]["state"] == "CUMPLE"
    assert records == before
    bottom = design_plates(config, pd.DataFrame(records[1:]), dict(kind="csv"), bundles)[0]
    assert next(c for c in bottom["stories"][0]["checks"] if c["name"].startswith("Cobertura"))["state"] == "CUMPLE"
    top = design_plates(config, pd.DataFrame(records[:1]), dict(kind="csv"), bundles)[0]
    assert top["state"] == "SIN VERIFICAR"


def test_boundary_stress_band_preserves_original_continuity_between_floors():
    stories = []
    for sigma, required in ((45, True), (35, False), (29, False)):
        detail = dict(method="ESFUERZO", sigma_compression_kg_cm2=sigma, stress_on_kg_cm2=42,
                      stress_off_kg_cm2=31.5, requires=required, required_length_cm=18)
        stories.append(dict(settings={"reinforcement_mode": "design"}, cases=[dict(boundary=detail, checks=[])]))
    stress_continuity(stories)
    assert [s["cases"][0]["boundary"]["requires"] for s in stories] == [True, True, False]
