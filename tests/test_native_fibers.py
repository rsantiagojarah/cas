"""Equivalencia de los motores con secciones asimétricas, huecos y todos los signos CSI."""
import math
import numpy as np
import pytest
from axis.sections import backend
from axis.sections.models import Section, Bar
from axis.sections.fibers import FiberSection
from axis.sections.axial import axial_state
from axis.sections.surface import moment_capacity, moment_capacities
from axis.interaction import InteractionSurface


def section(shape):
    if shape == "L":
        outer = ((0, 0), (60, 0), (60, 20), (20, 20), (20, 60), (0, 60))
        holes = (((4, 25), (10, 25), (10, 35), (4, 35)),)
        bars = (Bar(5, 5, 1), Bar(50, 10, 2), Bar(10, 50, 1.6))
    else:
        outer = ((-20, -15), (20, -15), (20, 15), (-20, 15))
        holes = ()
        bars = tuple(Bar(x, y, 1.6) for x, y in ((-15, -10), (-15, 10), (15, -10), (15, 10)))
        if shape == "asymmetric":
            bars += (Bar(12, 0, 2),)
    return Section(shape, ((outer, holes),), bars, 210, 4200)


@pytest.fixture
def native():
    return pytest.importorskip("cas_fibers_native")


@pytest.mark.parametrize("shape", ["rectangle", "asymmetric", "L"])
def test_native_matches_reference_integration_axial_equilibrium_and_phi(native, shape):
    reference = FiberSection(section(shape), 8, backend="python")
    accelerated = FiberSection(section(shape), 8, backend="rust")
    for angle in (0, 0.13, 1.2, 3.7, 5.1):
        for c in (1.5, 10, 37, 1000):
            for ultimate in (False, True):
                first = reference.state(c, angle, ultimate)
                second = accelerated.state(c, angle, ultimate)
                assert second["vector"] == pytest.approx(first["vector"], abs=1e-8)
                assert second["phi"] == pytest.approx(first["phi"], abs=1e-10)
        for p in (-0.8 * reference.axial_cap, -5, 0, 0.5 * reference.pt):
            for ultimate in (False, True):
                first = axial_state(reference, p, angle, ultimate)
                second = axial_state(accelerated, p, angle, ultimate)
                assert second["vector"] == pytest.approx(first["vector"], rel=1e-7, abs=1e-7)
                assert second["c_cm"] == pytest.approx(first["c_cm"], rel=1e-7)
                assert second["vector"][0] == pytest.approx(p, abs=1e-6)


@pytest.mark.parametrize("shape", ["rectangle", "asymmetric", "L"])
def test_native_batch_preserves_capacity_neutral_axis_signs_and_order(native, shape):
    reference = FiberSection(section(shape), 10, backend="python")
    accelerated = FiberSection(section(shape), 10, backend="rust")
    demands = [(-5, a, b, u) for a, b in ((0, 1), (0, -1), (1, 1), (-1, -1)) for u in (False, True)]
    demands.append((0, 0, 0, False))
    expected = moment_capacities(reference, demands)
    actual = moment_capacities(accelerated, demands)
    for a, b in zip(expected, actual):
        if a["moment_tf_m"] is None:
            assert a == b
        else:
            for field in ("moment_tf_m", "c_cm", "phi"):
                assert a[field] == pytest.approx(b[field], rel=2e-6, abs=1e-7)


def test_native_boundaries_and_errors_do_not_approve_outside_axial_domain(native):
    engine = FiberSection(section("rectangle"), backend="rust")
    for ultimate, lower, upper in ((False, -engine.p0, engine.pt), (True, -engine.axial_cap, 0.9 * engine.pt)):
        assert axial_state(engine, upper, 0, ultimate)["c_cm"] is None
        if not ultimate:
            assert axial_state(engine, lower, 0, ultimate)["c_cm"] is None
        for p in (lower - 1, upper + 1, math.nan):
            with pytest.raises(ValueError, match="dominio"):
                axial_state(engine, p, 0, ultimate)
    with pytest.raises(ValueError):
        engine.state(0, 0)


def test_native_surface_queries_match_reference_with_asymmetric_axes(native):
    points = [dict(angle=a, p=p, m2=m2*f, m3=m3*f)
              for a, m2, m3 in ((0, 0, 10), (90, 2, 0), (180, 0, -3), (270, -1, 0))
              for p, f in ((-100, 0), (-30, 0.7), (0, 1), (30, 0))]
    reference = InteractionSurface(points, backend="python")
    accelerated = InteractionSurface(points, backend="rust")
    for p in (-100, -50, -30, 0, 15, 30):
        for angle in np.linspace(0, 359, 13):
            assert accelerated.get_moment_nominal(p, angle) == pytest.approx(reference.get_moment_nominal(p, angle), abs=1e-8)
        for m2, m3 in ((0, 0), (2, -1), (-1, 4), (0, -2)):
            assert accelerated.demand_ratio(p, m2, m3) == pytest.approx(reference.demand_ratio(p, m2, m3), abs=1e-8)


def test_missing_native_backend_keeps_python_available_and_required_rust_fails(monkeypatch):
    monkeypatch.setattr(backend, "_extension", lambda: None)
    with backend.use_backend("auto"):
        assert FiberSection(section("rectangle")).backend == "python"
    with backend.use_backend("rust"), pytest.raises(RuntimeError, match="no instalado"):
        FiberSection(section("rectangle"))
    with pytest.raises(ValueError, match="desconocido"):
        backend.native_module("invalid")


def test_native_refinement_probes_preserve_reference_errors_including_degenerate_rays(native):
    from axis.sections.interpolation_error import chord_error

    rng = np.random.default_rng(17)
    ring = np.array([[2, 0], [0, 3], [-1, 0], [0, -2]])
    segments = np.stack((ring, np.roll(ring, -1, axis=0)), axis=1)
    actual = np.vstack((np.zeros(2), rng.normal(size=(40, 2))))
    center, scales = np.array([0.1, -0.2]), np.array([2.0, 3.0])
    expected = [chord_error(point, segments, center, scales) for point in actual]
    assert native.chord_errors(actual.tolist(), segments.tolist(), center.tolist(), scales.tolist()) == pytest.approx(expected)


def test_native_axial_sampling_batch_matches_python_and_keeps_node_order(native):
    from axis.sections.sampling import SurfaceSampler

    source = section("L")
    for ultimate in (False, True):
        reference = SurfaceSampler(FiberSection(source, 10, backend="python"), ultimate)
        accelerated = SurfaceSampler(FiberSection(source, 10, backend="rust"), ultimate)
        angles = [0, 0.3, 1.9, 3.5, 5.2]
        axials = np.linspace(*reference.bounds, 9)
        accelerated.preload((angle, p) for angle in angles for p in axials)
        a, av = reference.grid(angles, axials)
        b, bv = accelerated.grid(angles, axials)
        assert bv == pytest.approx(av, rel=1e-7, abs=1e-7)
        assert [(p["angle"], p["p"]) for p in a] == [(p["angle"], p["p"]) for p in b]
        for first, second in zip(a, b):
            if first["c_cm"] is not None:
                assert second["c_cm"] == pytest.approx(first["c_cm"], rel=1e-7)
