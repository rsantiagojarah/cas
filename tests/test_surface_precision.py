"""Regresión del error de 18.5 %, convergencia y rechazo de mallas insuficientes."""

import json
import math
import numpy as np
import pytest
from axis.data.plate_example import create_example
from axis.data.cad_sections import import_section
from axis.application.plate_sections import build_sections
from axis.sections.sampling import SurfaceSampler
from axis.sections.surface import generate_surface, moment_capacity
from axis.sections.refinement import refine_surface
from axis.sections.mesh import concrete_integrals
from axis.sections.models import Section, Bar
from axis.sections.fibers import FiberSection
from axis.interaction import InteractionSurface
from axis.muros.plate_cases import verify_case
from axis.application.plate_workflow import run_workflow
from docx import Document


@pytest.fixture(scope="module")
def example_bundle(tmp_path_factory):
    path = create_example(tmp_path_factory.mktemp("precision") / "example")
    config = json.loads(path.read_text(encoding="utf-8"))
    bundle = build_sections(config, path.parent, import_section)["S1"]
    assert "error" not in bundle, bundle
    return bundle, config, path


def coarse_surface(engine):
    sampler = SurfaceSampler(engine, True)
    axials = sorted(set([*np.linspace(*sampler.bounds, 15), 0.0]))
    points, _ = sampler.grid(np.linspace(0, 2 * math.pi, 12, endpoint=False), axials)
    return InteractionSurface(points)


def test_reported_asymmetric_case_is_reproduced_and_corrected(example_bundle):
    bundle, _, _ = example_bundle
    engine = bundle["engine"]
    direct = moment_capacity(engine, -10, math.sin(3 * math.pi / 4), math.cos(3 * math.pi / 4), True)["moment_tf_m"]
    coarse = coarse_surface(engine).get_moment_nominal(-10, 135)
    corrected = bundle["surface"].get_moment_nominal(-10, 135)
    assert direct == pytest.approx(21.809487729, rel=1e-6)
    assert coarse == pytest.approx(17.76441, abs=0.001)
    assert abs(coarse / direct - 1) > 0.18
    assert abs(corrected / direct - 1) <= 0.01
    assert bundle["surface_accuracy"]["ultimate"]["converged"]


@pytest.mark.parametrize("axial", [-150, -10, 25])
def test_off_grid_signed_directions_agree_with_compatibility(example_bundle, axial):
    bundle, _, _ = example_bundle
    for degree in (7, 37, 67, 97, 127, 135, 187, 217, 247, 277, 307, 337):
        angle = math.radians(degree)
        direct = moment_capacity(bundle["engine"], axial, math.sin(angle), math.cos(angle), True)["moment_tf_m"]
        sampled = bundle["surface"].get_moment_nominal(axial, degree)
        assert abs(sampled / direct - 1) <= 0.01, (axial, degree, sampled, direct)


def test_refinement_budget_is_explicit_and_never_silently_accepted(example_bundle):
    bundle, _, _ = example_bundle
    result = refine_surface(bundle["engine"], 12, 15, True, max_angles=12, max_stations=16, max_refinements=0)
    assert not result["convergence"]["converged"]
    assert result["convergence"]["estimated_relative_error"] > 0.1
    with pytest.raises(ValueError, match="tolerancia"):
        generate_surface(bundle["engine"], 12, 15, True, max_refinements=0)


def test_a_boolean_pass_cannot_hide_a_large_capacity_error(example_bundle):
    bundle, config, _ = example_bundle
    surface = coarse_surface(bundle["engine"])
    force = dict(P=-10, M2=1, M3=-1, V2=0, V3=0, T=0)
    settings = {
        **config["sections"]["S1"]["checks"],
        "height_cm": 300,
        "remaining_height_cm": 600,
        "total_height_cm": 600,
        "joint_Av_cm2": 30,
    }
    claimed = {kind: {"converged": True, "tolerance": 0.01, "estimated_relative_error": 0} for kind in ("nominal", "ultimate")}
    result = verify_case(bundle["engine"], force, settings, surface, {}, claimed)
    checks = {c["name"]: c for c in result["checks"]}
    assert checks["Interacción PMM"]["state"] == "CUMPLE"
    assert checks["Precisión de capacidad a P constante"]["state"] == "SIN VERIFICAR"
    assert result["state"] == "SIN VERIFICAR"


def test_saved_result_and_word_identify_the_refined_surfaces(example_bundle):
    _, _, config_path = example_bundle
    path = run_workflow(config_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["state"] == "CUMPLE", data["walls"]
    for kind in ("nominal", "ultimate"):
        accuracy = data["sections"]["S1"]["surface_accuracy"][kind]
        assert accuracy["converged"] and accuracy["estimated_relative_error"] <= accuracy["tolerance"]
    doc = Document(path.parent / "reporte_placas.docx")
    assert len(doc.inline_shapes) == 1
    assert not any("Datos de la corrida" in p.text or "malla convergente" in p.text for p in doc.paragraphs)
    assert (path.parent / "section_1_principal.png").is_file()


def test_vectorized_partial_fibers_match_hand_integrals_and_complements():
    triangles = np.array([[[0, 0], [10, 0], [0, 10]]], dtype=float)
    areas, centroids = np.array([50.0]), triangles.mean(axis=1)
    part = concrete_integrals(triangles, areas, centroids, np.array([1, 0]), 5)
    other = concrete_integrals(triangles, areas, centroids, np.array([-1, 0]), -5)
    assert part == pytest.approx([12.5, 12.5 * 20 / 3, 12.5 * 5 / 3])
    assert part + other == pytest.approx([50, 500 / 3, 500 / 3])


def test_uniaxial_compatibility_matches_independent_quadratic_equilibrium():
    outer = ((-20, -15), (20, -15), (20, 15), (-20, 15))
    bars = tuple(Bar(17, y, 2) for y in (-10, 10)) + tuple(Bar(-15, y, 2) for y in (-10, -3, 3, 10))
    engine = FiberSection(Section("analytical", ((outer, ()),), bars, 210, 4200), 10)
    comp, tension = 2 * math.pi, 4 * math.pi
    a = 0.85 * 210 * 30 * 0.85
    b = 6000 * comp - 0.85 * 210 * comp - 4200 * tension
    c = (-b + math.sqrt(b * b + 4 * a * 6000 * comp * 3)) / (2 * a)
    assert 0.85 * c > 4 and 0 < 6000 * (1 - 3 / c) < 4200
    concrete = 0.85 * 210 * 30 * 0.85 * c
    steel = 6000 * (1 - 3 / c) * comp
    moment = (concrete * (20 - 0.85 * c / 2) + (steel - 0.85 * 210 * comp) * 17 + 4200 * tension * 15) / 100000
    result = moment_capacity(engine, 0, 0, 1)
    assert result["c_cm"] == pytest.approx(c, rel=1e-8)
    assert result["moment_tf_m"] == pytest.approx(moment, rel=1e-8)
