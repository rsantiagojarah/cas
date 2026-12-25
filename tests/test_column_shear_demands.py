"""Capacidad en ambos sentidos, máximos axiales interiores, origen, ejes y sismo separado."""
from copy import deepcopy
import pytest
from axis.columnas.axes import vertical_frame
from axis.columnas.shear_demands import amplified_shear, design_demand, local_rule, nominal_local_surface
from axis.interaction import InteractionSurface, transform_demand
from column_shear_cases import inputs, context


def test_capacity_search_includes_the_axial_maximum_inside_the_interval():
    points = [dict(angle=angle, p=p, m2=m2*factor, m3=m3*factor)
              for angle, m2, m3 in ((0, 0, 10), (90, 3, 0), (180, 0, -4), (270, -3, 0))
              for p, factor in ((-1000, 0), (-50, 1), (1000, 0))]
    surface = InteractionSurface(points)
    assert surface.moment_capacity_range(-200, 100)["moment"] == pytest.approx(10)
    assert surface.moment_capacity_range(-200, 100)["p"] == pytest.approx(-50)
    assert surface.moment_capacity_range(-200, 100, 180)["moment"] == pytest.approx(4)
    with pytest.raises(ValueError, match="dominio"):
        surface.moment_capacity_range(-2000, 0)


def test_biaxial_component_envelope_does_not_underestimate_an_asymmetric_section():
    points = [dict(angle=angle, p=p, m2=m2*factor, m3=m3*factor)
              for angle, m2, m3 in ((0, 2, 10), (90, 6, 0), (180, -2, -5), (270, -6, 0))
              for p, factor in ((-1000, 0), (-50, 1), (1000, 0))]
    surface = InteractionSurface(points)
    axial = surface.moment_capacity_range(-200, 100, 0)
    envelope = surface.moment_component_range(-200, 100, 0)
    assert envelope["moment"] == pytest.approx(10)
    assert envelope["moment"] > axial["moment"]
    assert envelope["m2"] == pytest.approx(2)
    assert envelope["p"] == pytest.approx(-50)


def test_inverse_reference_returns_nominal_points_to_etabs_axes_and_origin():
    source = inputs()
    assignment = source["col_asignaciones"][0]
    assignment.update(Giro=90, Origen2=.03, Origen3=-.02)
    raw = source["diagramas"]["SEC_nominal"]
    transformed = [dict(point, **dict(zip(("p", "m2", "m3"), transform_demand(
        point["p"], point["m2"], point["m3"], 90, .03, -.02)))) for point in raw]
    surface = nominal_local_surface(transformed, assignment)
    original = InteractionSurface(raw)
    assert surface.get_moment_nominal(-50, 0) == pytest.approx(original.get_moment_nominal(-50, 0))
    assert surface.get_moment_nominal(-50, 90) == pytest.approx(original.get_moment_nominal(-50, 90))


def test_v2_uses_m3_and_v3_uses_m2_not_the_opposite():
    source = inputs()
    surface = nominal_local_surface(source["diagramas"]["SEC_nominal"], source["col_asignaciones"][0])
    args = source["col_esfuerzos"], dict(clear_height_cm=300), surface
    v2 = design_demand(args[0], 2, "21.6", *args[1:], {}, [])
    v3 = design_demand(args[0], 3, "21.6", *args[1:], {}, [])
    assert v2["Vcap"] == pytest.approx(1.25*(20+12)*.95/3)
    assert v3["Vcap"] == pytest.approx(1.25*(8+8)*.95/3)
    assert v2["Vu_Design"] >= v2["Vu_Analysis"]


def test_factor_25_multiplies_only_the_seismic_part_and_keeps_its_sign():
    row = dict(Story="S1", Unique_Name="C1", Station=0, Output_Case="U", Step_Type="", V2=6.5)
    base = [dict(row, Output_Case="G", V2=2), dict(row, Output_Case="S", V2=4)]
    result = amplified_shear(row, "V2", context(), base)
    assert result == dict(value=12.5, gravity=2.5, seismic=4)
    assert result["value"] != 2.5*row["V2"]
    bad = deepcopy(base)
    bad[0]["V2"] = -2
    with pytest.raises(ValueError, match="reproducen"):
        amplified_shear(row, "V2", context(), bad)


def test_spectral_maxmin_can_be_scaled_without_inventing_a_spectral_sign():
    definition = context()
    definition["cases"]["S"] = dict(type=4, seismic=True)
    row = dict(Story="S1", Unique_Name="C1", Station=0, Output_Case="U", Step_Type="Min", V2=-1.5)
    base = [dict(row, Output_Case="G", Step_Type="", V2=2)]
    result = amplified_shear(row, "V2", definition, base)
    assert result == dict(value=-7.5, gravity=2.5, seismic=-4)


def test_rule_follows_global_projection_and_does_not_infer_it_from_r():
    config = dict(systems=dict(X="muros", Y="porticos"))
    assert local_rule(config, vertical_frame(90), 2)[0] == "21.6"
    assert local_rule(config, vertical_frame(90), 3)[0] == "21.4"
    with pytest.raises(ValueError, match="sistemas distintos"):
        local_rule(config, vertical_frame(45), 2)


def test_214_can_use_full_capacity_when_branch_b_is_not_available():
    source = inputs("muros")
    surface = nominal_local_surface(source["diagramas"]["SEC_nominal"], source["col_asignaciones"][0])
    result = design_demand(source["col_esfuerzos"], 2, "21.4", dict(clear_height_cm=300), surface, {}, [])
    assert result["Vu_Design"] == max(result["Vu_Analysis"], result["Vcap"])
    assert result["V25"] is None and result["Amplification_Unavailable"]
    assert result["Capacity_Factor"] == 1
