"""La caché persiste entre procesos, relee CAD e invalida cualquier entrada numérica distinta."""
from copy import deepcopy
from dataclasses import replace
import json
import pytest
from axis.application import section_surfaces
from axis.application.section_surfaces import build_sections
from axis.data.section_cache import SurfaceStore
from axis.sections.models import Section, Bar


@pytest.fixture
def inputs(tmp_path):
    section = Section("R", ((((-20, -15), (20, -15), (20, 15), (-20, 15)), ()),),
                      tuple(Bar(x, y, 1.6) for x, y in ((-15, -10), (-15, 10), (15, -10), (15, 10))), 210, 4200)
    selection = dict(cad=dict(path="synthetic.dxf", layers=dict(concrete="C", bars="B")))
    config = dict(analysis=dict(angles=12, stations=15, surface_tolerance=0.05), sections={"R": selection})
    store = SurfaceStore(tmp_path / "cache")
    section_surfaces._GEOMETRY_CACHE.clear()
    return section, config, store


def test_restart_reuses_valid_cache_but_always_calls_importer(inputs, tmp_path, monkeypatch):
    section, config, store = inputs
    reads = []

    def importer(*args):
        reads.append(True)
        return section, {"read": len(reads)}

    first = build_sections(config, tmp_path, importer, store=store)["R"]
    section_surfaces._GEOMETRY_CACHE.clear()

    def forbidden(*args, **kwargs):
        raise AssertionError("Una sección sin cambios no debe regenerar superficies.")

    monkeypatch.setattr(section_surfaces, "refine_surface", forbidden)
    second = build_sections(config, tmp_path, importer, store=store)["R"]
    assert len(reads) == 2
    assert first["nominal"] == second["nominal"]
    assert first["ultimate"] == second["ultimate"]
    assert second["cad"] == {"read": 2}
    assert second["capacity_cache"] == {}


def test_tampered_or_unconverged_cache_is_rebuilt(inputs, tmp_path, monkeypatch):
    section, config, store = inputs
    importer = lambda *args: (section, {})
    first = build_sections(config, tmp_path, importer, store=store)["R"]
    cache_file = next(store.directory.glob("*.json"))
    record = json.loads(cache_file.read_text())
    record["payload"]["ultimate"][1]["m2"] += 10
    cache_file.write_text(json.dumps(record))
    section_surfaces._GEOMETRY_CACHE.clear()
    original = section_surfaces.refine_surface
    calls = []

    def counted(*args, **kwargs):
        calls.append(True)
        return original(*args, **kwargs)

    monkeypatch.setattr(section_surfaces, "refine_surface", counted)
    second = build_sections(config, tmp_path, importer, store=store)["R"]
    assert len(calls) == 2 and second["ultimate"] == first["ultimate"]


@pytest.mark.parametrize("change", ["steel", "material", "geometry", "precision", "algorithm"])
def test_changed_inputs_cannot_restore_old_surfaces(inputs, tmp_path, monkeypatch, change):
    section, config, store = inputs
    first = build_sections(config, tmp_path, lambda *args: (section, {}), store=store)["R"]
    config = deepcopy(config)
    if change == "steel":
        section = replace(section, bars=section.bars + (Bar(0, 0, 2),))
    elif change == "material":
        section = replace(section, fy=4300)
    elif change == "geometry":
        section = replace(section, regions=((((-22, -15), (22, -15), (22, 15), (-22, 15)), ()),))
    elif change == "precision":
        config["analysis"]["surface_tolerance"] = 0.04
    else:
        monkeypatch.setattr(section_surfaces, "SURFACE_ALGORITHM", "different-algorithm")
    second = build_sections(config, tmp_path, lambda *args: (section, {}), store=store)["R"]
    assert first["signature"] != second["signature"]
    assert all(second["surface_accuracy"][k]["converged"] for k in ("nominal", "ultimate"))
