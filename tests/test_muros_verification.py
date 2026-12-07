"""El resultado numérico, el CSV y el encabezado deben expresar el mismo estado."""

import copy
import pytest
from axis.operations.muros_diseno import diseno_muro_multi
from axis.muros.verification import verify_interaction
from axis.cli.muros_report import render_multi


def points():
    return [
        dict(angle=a, p=p, m2=m2 * s, m3=m3 * s)
        for a, m2, m3 in ((0, 0, 1000), (90, 100, 0), (180, 0, -500), (270, -50, 0))
        for p, s in ((-1000, 0), (0, 1), (300, 0))
    ]


def inputs(t=20):
    definition = dict(nombre="TEST", lm=400, t=t, fc=210, fy=4200, fyt=4200)
    data = {
        **definition,
        "pisos": [dict(piso=1, hm=300, Pu=-10000, Vu=1000, Mu=5_000_000, Mn_manual=500_000_000, c=50)],
    }
    result = diseno_muro_multi(data)
    force = dict(Story="Azotea", **{"Output Case": "COMBO", "Location": "Bottom", "Step Type": "", "P": -10, "M2": 0.2, "M3": 50})
    assignment = dict(Diagrama_Nominal="SEC", Diagrama_Ultimo="SEC", EjesConfirmados=True, Giro=0, Origen2=0, Origen3=0)
    diagrams = dict(SEC_ultimo=points(), SEC_nominal=points())
    return definition, result, force, assignment, diagrams


def verify(t=20, **overrides):
    definition, result, force, assignment, diagrams = inputs(t)
    force.update(overrides)
    output = verify_interaction(result, [force], assignment, diagrams, definition, {"Azotea": 1})
    return output, result


def test_pm_pass_does_not_overwrite_failed_geometry_or_shear():
    output, _ = verify(t=10)
    assert output["pisos"][0]["flexion_ok"] is True
    assert output["pisos"][0]["geometry_ok"] is False
    assert output["diseno_ok"] is False
    report = render_multi(output, [dict(piso=1, hm=300)], {})
    assert "TEST   ->   NO CUMPLE" in report


def test_success_and_failure_are_in_result_before_any_report_is_rendered():
    output, original = verify()
    assert output["diseno_ok"] is True
    before = copy.deepcopy(output)
    assert "TEST   ->   CUMPLE" in render_multi(output, [dict(piso=1, hm=300)], {})
    assert output == before
    assert "pm_resultados" not in original


def test_pure_axial_outside_surface_fails_even_with_zero_moments():
    output, _ = verify(P=-10000, M2=0, M3=0)
    assert output["diseno_ok"] is False
    assert output["pm_resultados"][0]["Estado"] == "NO CUMPLE"


def test_nominal_is_never_used_as_ultimate():
    definition, result, force, assignment, diagrams = inputs()
    del diagrams["SEC_ultimo"]
    output = verify_interaction(result, [force], assignment, diagrams, definition, {"Azotea": 1})
    assert output["diseno_ok"] is False
    assert "último" in output["pm_diagnosticos"][0]


def test_missing_floor_coverage_cannot_default_to_passing():
    definition, result, force, assignment, diagrams = inputs()
    result["pisos"].append({**result["pisos"][0], "piso": 2})
    output = verify_interaction(result, [force], assignment, diagrams, definition, {"Azotea": 1})
    assert output["diseno_ok"] is False
    assert output["pisos"][1]["pm_cobertura"] == 0


def test_demands_are_not_reflected_to_the_stronger_side_of_the_section():
    positive, _ = verify(P=0, M2=0, M3=600)
    negative, _ = verify(P=0, M2=0, M3=-600)
    assert positive["pm_resultados"][0]["Ratio"] < 1
    assert negative["pm_resultados"][0]["Ratio"] > 1
    assert negative["pm_resultados"][0]["M3"] == -600


def test_without_confirmed_axes_and_reference_only_pending_result_is_returned():
    definition, result, force, assignment, diagrams = inputs()
    del assignment["EjesConfirmados"]
    output = verify_interaction(result, [force], assignment, diagrams, definition, {"Azotea": 1})
    assert output["diseno_ok"] is False
    assert output["pisos"][0]["flexion_evaluada"] is False


def test_envelope_components_are_not_claimed_as_simultaneous_forces():
    definition, result, force, assignment, diagrams = inputs()
    force["Step Type"] = "Max"
    output = verify_interaction(result, [force], assignment, diagrams, definition, {"Azotea": 1})
    assert output["diseno_ok"] is False
    assert output["pm_resultados"][0]["Estado"] == "SIN VERIFICAR"
    assert "signos" in output["pm_resultados"][0]["diagnostico"]
