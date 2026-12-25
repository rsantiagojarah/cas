"""Flujo original de cantidades y verificaciones con superficies CAD por fibras."""

import copy
from dataclasses import asdict
from types import SimpleNamespace
import numpy as np
import pytest
from axis.muros.plate_webs import verify_webs
from axis.muros.plate_cases import verify_case
from axis.muros.plate_envelopes import independent_bounds
from axis.muros.plate_contacts import contact_normal
from axis.muros.plate_axial import axial_checks
from axis.muros.plate_stages import stage_results
from axis.sections.models import Section, Bar
from axis.sections.fibers import FiberSection


@pytest.fixture
def section():
    outline = ((-60, -12.5), (60, -12.5), (60, 12.5), (-60, 12.5))
    bars = tuple(Bar(x, y, 1.6, f"{x}:{y}", "web_bars") for x in (-55, -30, 0, 30, 55) for y in (-8, 8))
    return Section("TYPE", ((outline, ()),), bars, 210, 4200)


@pytest.fixture
def settings():
    return dict(height_cm=300, remaining_height_cm=600, total_height_cm=600, reinforcement_mode="design", R=6,
                joint_mu=1, joint_normal_kg=0, webs=[dict(axis=2, length_cm=120, thickness_cm=25)])


def force(**values):
    return dict(Story="Floor", **{"Output Case": "SX", "Step Type": "", "Step Number": None},
                Location="Bottom", P=-20, V2=20, V3=0, T=0, M2=0, M3=30, **values)


def state(checks, name):
    return next(check["state"] for check in checks if check["name"] == name)


def envelope():
    first, second = force(), force()
    first.update({"Step Type": "Max", "P": -10, "V2": 20, "M3": 30})
    second.update({"Step Type": "Min", "P": -60, "V2": -25, "M3": -40})
    return first, second


def test_quantity_design_needs_no_horizontal_diameter_spacing_or_joint_area(section, settings):
    before = asdict(section)
    checks, rows = verify_webs(section, force(), settings, 60, 3000)
    row = rows[0]
    assert row["rho_h_required"] >= 0.0025
    assert row["As_h_cm2_per_m"] == pytest.approx(row["rho_h_adopted"] * 2500)
    assert row["As_v_cm2_per_m"] > 0 and row["joint"]["Av_cm2"] > 0
    assert row["joint"]["source"] == "dimensionado"
    assert state(checks, "Alma 2: corte amplificado") == "CUMPLE"
    assert state(checks, "Alma 2: junta") == "CUMPLE"
    assert asdict(section) == before


def test_verify_mode_keeps_insufficient_horizontal_steel_fixed(section, settings):
    settings["reinforcement_mode"] = "verify"
    settings["webs"][0]["horizontal"] = dict(diameter_mm=4, spacing_cm=40, layers=2)
    before = copy.deepcopy(settings)
    checks, rows = verify_webs(section, force(), settings, 60, 3000)
    assert state(checks, "Alma 2: cuantía horizontal") == "NO CUMPLE"
    assert rows[0]["rho_h_adopted"] < rows[0]["rho_h_required"]
    assert settings == before
    stages = stage_results(dict(checks=[], cases=[dict(checks=checks)]))
    assert next(stage["state"] for stage in stages if stage["name"] == "Acero horizontal") == "NO CUMPLE"


def test_r_for_each_combination_and_nonseismic_capacity_exclusion(section, settings):
    settings.pop("R")
    settings.update(R_by_combination={"SX": 7, "SY": 3}, capacity_combinations=["SX", "SY"])
    maximum, minimum = envelope()
    axes = dict(rotation_deg=0, d2_m=0, d3_m=0)
    bounds = independent_bounds(maximum, [maximum, minimum], axes)
    _, sx = verify_webs(section, maximum, settings, None, 3000, bounds)
    _, sy = verify_webs(section, {**maximum, "Output Case": "SY"}, settings, None, 3000, bounds)
    _, gravity = verify_webs(section, {**maximum, "Output Case": "GRAVITY"}, settings, None, 3000, bounds)
    assert [rows[0]["factor_capacity"] for rows in (sx, sy, gravity)] == [7, 3, 1]


def test_max_min_does_not_skip_shear_axial_steel_joint_or_boundary_checks(section, settings):
    settings["reinforcement_mode"] = "verify"
    settings["joint_Av_cm2"] = 30
    engine = FiberSection(section, 20)
    maximum, minimum = envelope()
    bounds = independent_bounds(maximum, [maximum, minimum], dict(rotation_deg=0, d2_m=0, d3_m=0))
    row = verify_case(engine, maximum, settings, object(), {}, bounds=bounds)
    assert state(row["checks"], "Interacción PMM") == "SIN VERIFICAR"
    assert "c_nominal" not in row and "radial_ratio" not in row
    assert row["axial"]["p_min_tf"] == -60
    assert row["webs"][0]["Vu_analysis_kg"] == 25000
    assert row["webs"][0]["joint"]["Av_cm2"] > 0
    assert row["boundary"]["envelope"] is True
    assert any("cuantía horizontal" in item["name"] for item in row["checks"])


def test_interval_rotation_does_not_rotate_maxima_as_a_simultaneous_vector():
    maximum, minimum = envelope()
    maximum.update(M2=10, M3=20)
    minimum.update(M2=-30, M3=-40)
    bounds = independent_bounds(maximum, [maximum, minimum], dict(rotation_deg=45, d2_m=0, d3_m=0))
    assert bounds["ranges"]["M2"] == pytest.approx(np.array([-70, 30]) / np.sqrt(2))
    assert bounds["ranges"]["M3"] == pytest.approx(np.array([-50, 50]) / np.sqrt(2))


def test_missing_extreme_stays_pending_without_losing_geometry_and_steel(section, settings):
    maximum, _ = envelope()
    bounds = independent_bounds(maximum, [maximum], dict(rotation_deg=0, d2_m=0, d3_m=0))
    row = verify_case(FiberSection(section, 20), maximum, settings, object(), {}, bounds=bounds)
    assert state(row["checks"], "Alma 2: corte amplificado") == "SIN VERIFICAR"
    assert state(row["checks"], "Alma 2: espesor") == "CUMPLE"
    assert row["webs"][0]["rho_v_drawn"] > 0


def test_pm_failure_does_not_abort_independent_design(section, settings):
    def failed(*args):
        raise ValueError("capacity not available")

    row = verify_case(FiberSection(section, 20), force(), settings, SimpleNamespace(demand_ratio=failed), {})
    assert row["webs"][0]["As_h_cm2_per_m"] > 0
    assert row["webs"][0]["joint"]["Av_cm2"] > 0


def test_contact_uses_least_available_compression_and_never_the_absolute_tension():
    rows = [dict(Pier="W", Story="L", Location="Bottom", **{"Output Case": case}, P=p)
            for case, p in (("Dead", -10), ("CM", -20))]
    result = contact_normal(rows, "W", "L", ["Dead", "CM"])
    assert result["normal_kg"] == 9000
    rows[0]["P"] = 3
    assert contact_normal(rows, "W", "L", ["Dead", "CM"])["normal_kg"] == 0
    assert contact_normal(rows[:1], "W", "L", ["Dead", "CM"])["known"] is False


def test_empirical_axial_capacity_is_only_auxiliary_and_reports_its_domain(section, settings):
    engine = FiberSection(section, 20)
    checks, axial = axial_checks(engine, {**force(), "M3": 0}, settings)
    assert axial["empirical"]["applicable"] is True
    assert state(checks, "Dominio axial de diseño") == "CUMPLE"
    checks, axial = axial_checks(engine, {**force(), "M2": 100}, settings)
    assert axial["empirical"]["applicable"] is False
    assert state(checks, "Dominio axial de diseño") == "CUMPLE"


def test_upper_shear_bound_cannot_be_reported_as_a_proven_actual_failure(section, settings):
    maximum, minimum = envelope()
    bounds = independent_bounds(maximum, [maximum, minimum], dict(rotation_deg=0, d2_m=0, d3_m=0))
    checks, rows = verify_webs(section, maximum, settings, None, 3000, bounds)
    assert rows[0]["Vn_kg"] > rows[0]["Vn_max_kg"]
    assert state(checks, "Alma 2: límite Vn") == "SIN VERIFICAR"


def test_net_tension_does_not_credit_permanent_contact_compression(section, settings):
    settings["joint_normal_kg"] = 100000
    checks, rows = verify_webs(section, {**force(), "P": 5}, settings, 60, 3000)
    assert rows[0]["joint"]["compression_contact_kg"] == 0
