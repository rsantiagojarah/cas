"""Mínimos y esbeltez E.060 con secciones/demandas simuladas; nunca usa COM."""
from copy import deepcopy
import json
import math

import pytest

from axis.application.column_design import run_column_design
from axis.columnas.axes import vertical_frame
from axis.columnas.cm import compute_case_cm
from axis.columnas.delta import compute_delta
from axis.columnas.demands import design_vectors
from axis.columnas.fiber_properties import check_fiber_properties
from axis.columnas.forces import compute_final_forces
from axis.columnas.limits import CALCULATION_VERSION
from axis.columnas.stability import compute_second_order
from axis.columnas.verification import compute_pm_summary, compute_pm_verification
from axis.data.column_project import encode_csv, encode_json, load_design, publish
from axis.reportes.column_design_text import render_design


def prop(**updates):
    return dict(dict(Story="S1", Unique_Name="C1", k=1, lu=400, Ix=160000, Iy=90000,
                     Ag=1200, Ec=250000, fc=210, fy=4200, Bd=.5, h2=30, h3=40), **updates)


def force(**updates):
    return dict(dict(Story="S1", Unique_Name="C1", Station=0, Output_Case="G", Step_Type="",
                     P=-100, M2=-.01, M3=.01), **updates)


def orders(**updates):
    return [dict(dict(Story="S1", Unique_Name="C1", Direction=d, Arriostrado="Si",
                      Ignorar_2do_Orden="No", Estado="VERIFICADO"), **updates) for d in ("X", "Y")]


def amplify(rows, properties=None, stability=None):
    cm = [dict(Story="S1", Unique_Name="C1", Cm_X=1, Cm_Y=1)]
    delta = compute_delta([properties or prop()], cm, rows, stability or orders())
    return compute_final_forces(rows, delta), delta


def test_minimum_precedes_magnification_and_respects_local_axes_units_and_signs():
    original = force()
    rows, delta = amplify([original])
    row, factor = rows[0], delta[0]
    assert row["Estado"] == "VERIFICADO"
    assert row["M2"] == pytest.approx(-2.7 * factor["Delta_Y"])
    assert row["M3"] == pytest.approx(2.4 * factor["Delta_X"])
    assert row["M2_Min_tf_m"] == pytest.approx(abs(row["M2"]))
    assert row["ETABS_M2"] == -.01 and row["ETABS_M3"] == .01 and row["P"] == -100
    assert original == force()  # No se modifican las filas fuente.


def test_minimum_does_not_reduce_a_larger_moment():
    rows, delta = amplify([force(M2=-20, M3=10)])
    assert rows[0]["M2"] == pytest.approx(-20 * delta[0]["Delta_Y"])


@pytest.mark.parametrize("p", [0, 20])
def test_tension_and_zero_axial_do_not_create_a_minimum(p):
    rows, _ = amplify([force(P=p)], properties=prop(h2=None, h3=None))
    assert rows[0]["Estado"] == "VERIFICADO"
    assert rows[0]["M2"] == -.01 and rows[0]["M3"] == .01


def test_short_column_does_not_require_depths_for_the_slender_column_minimum():
    rows, _ = amplify([force()], properties=prop(h2=None, h3=None), stability=orders(Ignorar_2do_Orden="Si"))
    assert rows[0]["Estado"] == "VERIFICADO" and rows[0]["M2"] == -.01


def test_missing_depth_is_pending_instead_of_assuming_a_rectangular_section():
    rows, delta = amplify([force()], properties=prop(h2=None))
    assert delta[0]["Estado"] == rows[0]["Estado"] == "SIN VERIFICAR"
    assert "h2" in rows[0]["Motivo"] and rows[0]["M2"] == -.01


def test_zero_moments_check_both_signs_without_falsifying_etabs_data():
    rows, _ = amplify([force(M2=0, M3=0)])
    assert rows[0]["M2"] == rows[0]["M3"] == 0
    vectors, method = design_vectors(rows[0], rows)
    assert len(vectors) == 4 and "ambos sentidos" in method
    assert {math.copysign(1, v[1]) for v in vectors} == {-1, 1}
    points = [dict(angle=a, p=p, m2=m2 * f, m3=m3 * f)
              for a, m2, m3 in ((0, 0, 100), (90, 100, 0), (180, 0, -.1), (270, -100, 0))
              for p, f in ((-1000, 0), (0, 1), (1000, 0))]
    assigned = [dict(Unique_Name="C1", Diagrama_Ultimo="S", EjesConfirmados=True, Giro=0, Origen2=0, Origen3=0)]
    checked = compute_pm_verification(rows, assigned, {}, {"S": points})
    assert checked[0]["Cumple"] == "No" and checked[0]["M3"] < 0


def test_null_end_moments_use_cm_one_when_the_minimum_governs():
    rows = [force(M2=0, M3=0), force(M2=0, M3=0, Station=4)]
    cm = compute_case_cm(rows, orders())[0]
    assert cm["Cm_X"] == cm["Cm_Y"] == 1


def test_max_min_minimum_uses_each_hypothesis_p_and_does_not_invert_imported_bounds():
    rows, _ = amplify([force(P=-10, M2=.02, M3=.03, Step_Type="Max"),
                       force(P=-100, M2=.01, M3=.02, Step_Type="Min")])
    assert rows[0]["M2"] > rows[1]["M2"]  # Cota importada; el mínimo se aplica a las hipótesis.
    vectors, method = design_vectors(rows[0], rows)
    assert "no simultaneidad" in method
    for p, m2, m3 in vectors:
        assert m2 >= -p * rows[0]["Min_Ecc_M2_m"] - 1e-12
        assert m3 >= -p * rows[0]["Min_Ecc_M3_m"] - 1e-12


@pytest.mark.parametrize("slender,expected", [(100, "VERIFICADO"), (100.001, "NO CUMPLE")])
def test_slenderness_limit_boundary_and_known_failure_propagation(slender, expected):
    properties = prop(lu=slender * math.sqrt(90000 / 1200))
    end = dict(Story="S1", Unique_Name="C1", M1_X=1, M2_X=1, M1_Y=1, M2_Y=1)
    q = [dict(Story="S1", Direction=d, Classification="Arriostrado") for d in ("X", "Y")]
    order = compute_second_order([end], [properties], q, {"C1": vertical_frame(0)}, [force(P=-.1)])
    assert order[0]["Estado"] == expected
    if expected == "NO CUMPLE":
        final, delta = amplify([force(P=-.1)], properties, order)
        assert delta[0]["Estado"] == final[0]["Estado"] == "NO CUMPLE"
        checks = compute_pm_verification(final, [], {}, {})
        summary = compute_pm_summary(checks)[0]
        assert checks[0]["Cumple"] == "No" and summary["Estado"] == "NO CUMPLE"
        assert "10.11.5" in summary["Motivo"] and summary["Ratio_Max"] is None


def test_depths_are_rotated_from_the_cad_contour_to_etabs_axes():
    bundle = dict(definition=dict(fc=210, fy=4200,
                                 regions=[([(-15, -20), (15, -20), (15, 20), (-15, 20)], [])]),
                  properties=dict(area_cm2=1200, inertia_cm4=[[90000, 0], [0, 160000]]))
    reference = dict(EjesConfirmados=True, Giro=90)
    depths = check_fiber_properties(prop(Ix=90000, Iy=160000), reference, bundle)
    assert depths["h2"] == pytest.approx(40) and depths["h3"] == pytest.approx(30)


def test_pure_tension_is_not_mislabeled_as_a_compression_slenderness_failure():
    end = dict(Story="S1", Unique_Name="C1", M1_X=1, M2_X=1, M1_Y=1, M2_Y=1)
    q = [dict(Story="S1", Direction=d, Classification="Arriostrado") for d in ("X", "Y")]
    order = compute_second_order([end], [prop(lu=1400)], q, {"C1": vertical_frame(0)}, [force(P=10)])
    assert all(r["Estado"] == "VERIFICADO" for r in order)


def test_full_pipeline_saves_failure_and_rejects_a_result_from_the_old_calculation(tmp_path):
    tables = dict(col_props=[prop(lu=1400)], col_esfuerzos=[force(P=-.1), force(P=-.1, Station=14)],
                  col_factor_r=[dict(R_X=7, R_Y=3)], col_alturas=[dict(Story="S1", Height=14)],
                  col_drifts=[dict(Story="S1", Output_Case=c, Drift=.001) for c in ("SPX", "SPY")],
                  col_story_forces=[dict(Story="S1", Output_Case="SX", P=100, VX=50, VY=0),
                                    dict(Story="S1", Output_Case="SY", P=100, VX=0, VY=50)])
    files = {f"elements/{name}.csv": encode_csv(rows) for name, rows in tables.items()}
    files["elements/col_ejes.json"] = encode_json({"C1": vertical_frame(0)})
    publish(tmp_path, files)
    result = run_column_design(tmp_path)
    assert result["state"] == "NO CUMPLE" and result == load_design(tmp_path)
    text = render_design(result)
    assert "NO CUMPLE" in text and "10.11.5" in text and "sin verificar" in text
    saved = tmp_path / "results/columnas/diseno.json"
    old = deepcopy(result)
    old.pop("calculation_version")
    saved.write_text(json.dumps(old), encoding="utf-8")
    with pytest.raises(ValueError, match="antiguo"):
        load_design(tmp_path)
    assert result["calculation_version"] == CALCULATION_VERSION
