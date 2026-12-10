"""Ejes nativos, correspondencia geométrica y demandas preservadas ante errores."""

import copy
import pandas as pd
import pytest
from axis.application.plate_axes import resolve_axes
from axis.application.plate_inputs import transform_force
from axis.application.plate_design import design_plates


@pytest.fixture
def context():
    polygon = [[-2, -1], [2, -1], [2, 1], [-2, 1]]
    bars = [dict(x=-1.5, y=-0.5, diameter=0.2), dict(x=1.5, y=0.5, diameter=0.3)]
    definition = dict(regions=[[polygon, []]], bars=bars)
    floor = dict(name="Story1", section="S1", height_cm=300, elevation_cm=300)
    wall = dict(pier="ANY-NAME", axes=dict(mode="section_designer", section_name="SD"), stories=[floor])
    config = dict(sections={"S1": dict(cad=dict(rotation_deg=0, units="cm"))}, combinations=["U1"], walls=[wall])
    bundle = dict(definition=definition, cad=dict(origin_cad=[100, 200]), engine=object(), surface=object(), capacity_cache={})
    native = dict(axis_angle_deg=90, Top=[0.8, 1.7, 3], Bottom=[0.8, 1.7, 0], vertical=True, sections=dict(Top="SD", Bottom="SD"))
    references = dict(
        piers={"ANY-NAME": dict(stories={"Story1": native})},
        sections={"SD": dict(polygon_cm=copy.deepcopy(polygon), bars_cm=[[-1.5, -0.5, 0.2], [1.5, 0.5, 0.3]])},
    )
    force = dict(
        Story="Story1", Pier="ANY-NAME", **{"Output Case": "U1", "Step Type": ""}, Location="Top", P=-10, V2=2, V3=3, T=5, M2=7, M3=-4
    )
    return config, wall, floor, bundle, dict(kind="csv", references=references), force


def resolved(context, axes=None):
    config, wall, floor, bundle, meta, force = context
    return resolve_axes(axes or wall["axes"], config, wall, floor, force, bundle, meta)


def test_sd_uses_pier_local_axes_independently_of_global_angle(context):
    axes = resolved(context)
    assert axes["confirmed"] is True
    assert (axes["rotation_deg"], axes["d2_m"], axes["d3_m"]) == (0, 0, 0)
    assert axes["pier_axis_global_deg"] == 90
    assert transform_force(context[-1], axes)["M3"] == -4
    assert "confirmed" not in context[1]["axes"]


def test_cad_rotation_is_applied_to_geometry_and_all_signed_forces(context):
    context[0]["sections"]["S1"]["cad"]["rotation_deg"] = 90
    definition = context[3]["definition"]
    definition["regions"] = [[[[y, -x] for x, y in definition["regions"][0][0]], []]]
    definition["bars"] = [dict(x=b["y"], y=-b["x"], diameter=b["diameter"]) for b in definition["bars"]]
    force = transform_force(context[-1], resolved(context))
    assert [force[k] for k in ("P", "V2", "V3", "T", "M2", "M3")] == pytest.approx([-10, 3, -2, 5, -4, -7])


def test_sd_sheet_translation_does_not_create_model_eccentricity(context):
    section = context[4]["references"]["sections"]["SD"]
    section["polygon_cm"] = [[x + 1000, y + 2000] for x, y in section["polygon_cm"]]
    section["bars_cm"] = [[x + 1000, y + 2000, d] for x, y, d in section["bars_cm"]]
    assert resolved(context)["d2_m"] == 0
    assert resolved(context)["d3_m"] == 0


def test_global_cad_uses_native_centroid_and_pier_angle(context):
    axes = resolved(context, dict(mode="global_cad"))
    assert axes["rotation_deg"] == -90
    assert (axes["d2_m"], axes["d3_m"]) == pytest.approx((0.3, -0.2))
    force = transform_force(context[-1], axes)
    assert [force[k] for k in ("P", "V2", "V3", "T", "M2", "M3")] == pytest.approx([-10, -3, 2, 3.7, 7, 5])


@pytest.mark.parametrize("problem", ["assignment", "geometry", "bars", "inclined"])
def test_native_reference_mismatches_cannot_be_confirmed(context, problem):
    if problem == "assignment":
        context[4]["references"]["piers"]["ANY-NAME"]["stories"]["Story1"]["sections"]["Top"] = "OTHER"
    elif problem == "geometry":
        context[3]["definition"]["regions"][0][0][0] = [-3, -1]
    elif problem == "bars":
        context[3]["definition"]["bars"][0]["x"] += 0.1
    else:
        context[4]["references"]["piers"]["ANY-NAME"]["stories"]["Story1"]["vertical"] = False
    with pytest.raises(ValueError):
        resolved(context)


def test_all_raw_demands_survive_unconfirmed_axes_and_have_separate_preview(context):
    config, wall, _, bundle, meta, raw = context
    wall["axes"] = dict(confirmed=False, rotation_deg=90, d2_m=0.2, d3_m=0.3)
    second = {**raw, "Location": "Bottom", "M3": -40, "Step Type": "Max"}
    frame = pd.DataFrame([raw, second])
    before = frame.copy(deep=True)
    result = design_plates(config, frame, meta, {"S1": bundle})
    cases = result[0]["stories"][0]["cases"]
    assert len(cases) == 2
    assert result[0]["state"] == "SIN VERIFICAR"
    assert all(case["display_reference"] == "provisional" and "force" not in case for case in cases)
    assert cases[0]["raw_force"]["M3"] == -4
    assert cases[0]["display_force"]["M2"] == pytest.approx(-6)
    assert cases[1]["raw_force"]["Step Type"] == "Max"
    pd.testing.assert_frame_equal(frame, before)


def test_missing_section_preserves_every_force_for_display(context):
    config, wall, _, _, meta, raw = context
    result = design_plates(config, pd.DataFrame([raw, {**raw, "Location": "Bottom"}]), meta, {"S1": {"error": "bad section"}})
    cases = result[0]["stories"][0]["cases"]
    assert len(cases) == 2
    assert all(c["display_reference"] == "etabs_unmapped" and c["state"] == "SIN VERIFICAR" for c in cases)


def test_native_axes_are_resolved_for_each_pier_story_and_end(context, monkeypatch):
    config, _, _, bundle, meta, raw = context

    def verify(engine, force, *args):
        return dict(force=dict(force), state="SIN VERIFICAR", checks=[dict(name="example", state="SIN VERIFICAR")])

    monkeypatch.setattr("axis.application.plate_design.verify_case", verify)
    result = design_plates(config, pd.DataFrame([raw, {**raw, "Location": "Bottom"}]), meta, {"S1": bundle})
    cases = result[0]["stories"][0]["cases"]
    assert {case["axes"]["location"] for case in cases} == {"Top", "Bottom"}
    assert all(c["display_reference"] == "confirmed" for c in cases)
    assert cases[0]["force"]["M2"] == raw["M2"]


def test_sd_reference_for_predimension_does_not_claim_cad_geometry_was_checked(context):
    config, wall, floor, _, meta, force = context
    reference = resolve_axes(wall["axes"], config, wall, floor, force, None, meta, preliminary=True)
    assert reference["geometry_matched"] is False
    assert reference["rotation_deg"] == 0


def test_invalid_sd_contour_never_becomes_a_confirmed_reference(context):
    context[4]["references"]["sections"]["SD"]["polygon_cm"][0][0] = float("nan")
    with pytest.raises(ValueError, match="inválido"):
        resolved(context)


def test_model_detects_reversed_long_short_sd_axes_and_does_not_guess_a_rotation(context):
    native = context[4]["references"]["piers"]["ANY-NAME"]["stories"]["Story1"]
    native.update(planar=True, Top_dimensions_cm=[2, 4], Bottom_dimensions_cm=[2, 4])
    with pytest.raises(ValueError, match="intercambiadas"):
        resolved(context)
    assert context[1]["axes"].get("placement_rotation_deg") is None


def test_declared_geometry_placement_and_cad_basis_keep_native_force_components(context):
    native = context[4]["references"]["piers"]["ANY-NAME"]["stories"]["Story1"]
    native.update(planar=True, Top_dimensions_cm=[2, 4], Bottom_dimensions_cm=[2, 4])
    context[0]["sections"]["S1"]["cad"]["rotation_deg"] = 90
    context[1]["axes"]["placement_rotation_deg"] = -90
    definition = context[3]["definition"]
    definition["regions"] = [[[[y, -x] for x, y in definition["regions"][0][0]], []]]
    definition["bars"] = [dict(x=b["y"], y=-b["x"], diameter=b["diameter"]) for b in definition["bars"]]
    axes = resolved(context)
    assert axes["rotation_deg"] == 0
    assert axes["model_orientation_checked"] is True
    actual = transform_force(context[-1], axes)
    assert [actual[k] for k in ("P", "V2", "V3", "T", "M2", "M3")] == [-10, 2, 3, 5, 7, -4]
