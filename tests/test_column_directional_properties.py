"""Compatibilidad histórica, cálculos por dirección e importación/edición sin modelos reales."""
from copy import deepcopy
import math
import pytest

from axis.application.column_import import import_columns
from axis.application.column_properties import update_properties
from axis.columnas.axes import vertical_frame
from axis.columnas.delta import compute_delta
from axis.columnas.stability import compute_second_order
from axis.columnas.validation import direction_properties, property_state
from axis.cli import columnas_properties, columnas_properties_bulk
from axis.cli.columnas_properties_values import parse_values
from axis.core.database import read_csv, read_json
from axis.core.exceptions import InvalidInput
from axis.data.column_project import encode_csv, encode_json, publish


def prop(**changes):
    row = dict(Story="S1", Unique_Name="C1", k2=0.7, k3=1.2, lu2=240, lu3=270,
               Ix=160000, Iy=90000, Ag=1200, Ec=250000, fc=210, fy=4200, Bd=0.5, h2=30, h3=40)
    return dict(row, **changes)


def snapshot(properties):
    return {"tables": {"col_props": properties, "col_esfuerzos": [dict(Story="S1", Unique_Name="C1")],
                       "col_story_forces": [dict(Story="S1")], "col_drifts": [dict(Story="S1")],
                       "col_alturas": [dict(Story="S1")]}, "frames": {}, "metadata": {"model": "edificio.EDB"}}


def test_legacy_common_k_lu_remain_valid_but_explicit_invalid_direction_never_falls_back():
    row = prop(k=1, lu=300, k2="", k3="", lu2="", lu3="")
    assert direction_properties(row, 2) == direction_properties(row, 3) == (1, 300)
    row["k2"] = 0
    with pytest.raises(ValueError):
        direction_properties(row, 2)


def test_named_manual_values_accept_both_directions_and_explicit_material_modulus():
    row = parse_values(["--k2", "0.7", "--k3", "1.2", "--lu2", "240", "--lu3", "270", "--ix", "160000",
                        "--iy", "90000", "--ag", "1200", "--bd", "0.5", "--ec", "250000"])
    assert direction_properties(row, 2) == (0.7, 240) and row["Ec"] == 250000
    with pytest.raises(InvalidInput):
        parse_values(["--k2", "0.7", "--lu2", "240", "--ix", "160000", "--iy", "90000", "--ag", "1200", "--bd", "0.5"])


def test_slenderness_and_critical_load_use_the_same_axis_as_the_moment():
    row = dict(Story="S1", Unique_Name="C1", M1_X=1, M2_X=2, M1_Y=1, M2_Y=2)
    stability = compute_second_order([row], [prop()],
                                    [dict(Story="S1", Direction=d, Classification="Arriostrado") for d in ("X", "Y")],
                                    {"C1": vertical_frame(0)})
    directions = {record["Direction"]: record for record in stability}
    assert directions["X"]["(k*lu)/r"] == pytest.approx(1.2*270/math.sqrt(90000/1200))
    assert directions["Y"]["(k*lu)/r"] == pytest.approx(0.7*240/math.sqrt(160000/1200))
    cm = [dict(Story="S1", Unique_Name="C1", Cm_X=1, Cm_Y=1)]
    forces = [dict(Story="S1", Unique_Name="C1", P=-10)]
    result = compute_delta([prop()], cm, forces, stability)[0]
    assert result["Pc_X"] == pytest.approx(math.pi**2*(0.4*250000*90000/1.5)/(1.2*270)**2)
    assert result["Pc_Y"] == pytest.approx(math.pi**2*(0.4*250000*160000/1.5)/(0.7*240)**2)


def test_import_publishes_properties_with_forces_and_preserves_explicit_bd_for_the_same_model(tmp_path):
    captured = snapshot([prop(Bd=None)])
    import_columns(tmp_path, capture=lambda _: deepcopy(captured), bd=0.4)
    stored = read_csv(tmp_path, "col_props")[0]
    assert stored["Estado"] == "VERIFICADO" and float(stored["Bd"]) == 0.4
    source = read_json(tmp_path, "col_import.json")["properties"]["S1"]["C1"]
    assert source["Bd"]["source"] == "usuario: --bd"
    import_columns(tmp_path, capture=lambda _: deepcopy(captured))
    assert float(read_csv(tmp_path, "col_props")[0]["Bd"]) == 0.4
    captured["metadata"]["model"] = "otro.EDB"
    import_columns(tmp_path, capture=lambda _: deepcopy(captured))
    stored = read_csv(tmp_path, "col_props")[0]
    assert stored["Bd"] == "" and stored["Estado"] == "SIN VERIFICAR"


def test_bad_refresh_does_not_reuse_old_k_geometry_or_material_values(tmp_path):
    import_columns(tmp_path, capture=lambda _: snapshot([prop()]), bd=0.5)
    broken = prop(k2=None, lu2=None, Ag=None, fy=None, Bd=None)
    import_columns(tmp_path, capture=lambda _: snapshot([broken]))
    row = read_csv(tmp_path, "col_props")[0]
    assert all(row[name] == "" for name in ("k2", "lu2", "Ag", "fy"))
    assert row["Estado"] == "SIN VERIFICAR"


def test_partial_updates_complete_imported_properties_without_recalculating_ec_or_touching_other_types(tmp_path, monkeypatch):
    imported = [property_state(prop(Bd=None)), property_state(prop(Unique_Name="C2", k2=None, Bd=None))]
    publish(tmp_path, {"elements/col_props.csv": encode_csv(imported)})
    monkeypatch.setattr(columnas_properties, "_project", lambda: tmp_path)
    message = columnas_properties.handle_columna_props(["C1", "--actualizar", "--bd", "0.5"])
    rows = read_csv(tmp_path, "col_props")
    assert "1 columna" in message and rows[0]["Estado"] == "VERIFICADO"
    assert float(rows[0]["Ag"]) == 1200 and float(rows[0]["Ec"]) == 250000
    assert rows[1]["Estado"] == "SIN VERIFICAR" and rows[1]["Bd"] == ""
    monkeypatch.setattr(columnas_properties_bulk, "_project", lambda: tmp_path)
    columnas_properties_bulk.handle_columna_props_bulk(["--todas", "--actualizar", "--bd", "0.4"])
    assert read_csv(tmp_path, "col_props")[1]["Estado"] == "SIN VERIFICAR"
    update_properties(tmp_path, ["C2"], {"k2": 0.8})
    assert read_csv(tmp_path, "col_props")[1]["Estado"] == "VERIFICADO"


def test_invalid_or_unknown_partial_updates_do_not_write_any_files(tmp_path):
    publish(tmp_path, {"elements/col_props.csv": encode_csv([prop()])})
    before = (tmp_path / "elements/col_props.csv").read_bytes()
    for names, changes in ((["C1"], {"k2": 0}), (["C1", "C2"], {"Bd": 0.5}), (["C1"], {"fy": float("nan")})):
        with pytest.raises(ValueError):
            update_properties(tmp_path, names, changes)
        assert (tmp_path / "elements/col_props.csv").read_bytes() == before


def test_no_bd_is_invented_and_incomplete_rows_remain_visible_in_the_saved_report(tmp_path):
    from axis.reportes.column_design_text import render_stage

    import_columns(tmp_path, capture=lambda _: snapshot([prop(Bd=None)]))
    rows = read_csv(tmp_path, "col_props")
    assert rows[0]["Estado"] == "SIN VERIFICAR"
    output = render_stage({"tables": {"props": rows}}, "props")
    assert all(name in output for name in ("k2", "lu3", "Bd", "SIN VERIFICAR"))


def test_empty_or_duplicate_property_captures_do_not_replace_existing_inputs(tmp_path):
    import_columns(tmp_path, capture=lambda _: snapshot([prop()]), bd=0.5)
    before = {file.relative_to(tmp_path): file.read_bytes() for file in tmp_path.rglob("*") if file.is_file()}
    for properties in ([], [prop(), prop()]):
        with pytest.raises(ValueError, match="incompleta o duplicada"):
            import_columns(tmp_path, capture=lambda _: snapshot(properties))
        assert before == {file.relative_to(tmp_path): file.read_bytes() for file in tmp_path.rglob("*") if file.is_file()}


def test_imported_directional_properties_feed_the_existing_complete_design_and_saved_report(tmp_path):
    from axis.application.column_design import run_column_design
    from axis.data.column_project import load_design
    from axis.reportes.column_design_text import render_design

    captured = snapshot([prop(Bd=None)])
    captured["tables"].update(
        col_esfuerzos=[dict(Story="S1", Unique_Name="C1", Station=station, Output_Case="G", Step_Type="", P=-10, M2=1, M3=1)
                       for station in (0, 3)],
        col_story_forces=[dict(Story="S1", Output_Case="SX", P=100, VX=50, VY=0),
                          dict(Story="S1", Output_Case="SY", P=100, VX=0, VY=50)],
        col_drifts=[dict(Story="S1", Output_Case=case, Drift=0.001) for case in ("SPX", "SPY")],
        col_alturas=[dict(Story="S1", Height=3)])
    captured["frames"] = {"C1": vertical_frame(0)}
    import_columns(tmp_path, 7, 3, capture=lambda _: captured, bd=0.5)
    points = [dict(angle=angle, p=p, m2=m2*factor, m3=m3*factor)
              for angle, m2, m3 in ((0, 0, 100), (90, 100, 0), (180, 0, -100), (270, -100, 0))
              for p, factor in ((-1000, 0), (0, 1), (1000, 0))]
    assignment = dict(Unique_Name="C1", Diagrama_Nominal="SEC", Diagrama_Ultimo="SEC", EjesConfirmados=True,
                      Giro=0, Origen2=0, Origen3=0)
    publish(tmp_path, {"elements/col_asignaciones.csv": encode_csv([assignment]),
                       "elements/diagramas.json": encode_json({"SEC_nominal": points, "SEC_ultimo": points})})
    result = run_column_design(tmp_path)
    assert result["state"] == "CUMPLE" and load_design(tmp_path) == result
    delta = result["tables"]["delta"][0]
    assert delta["Pc_X"] != delta["Pc_Y"]
    assert "k2" in render_design(result) and "PASO 9:" in render_design(result)


def test_etabs_import_cli_and_full_workflow_forward_bd_without_changing_old_arguments(tmp_path, monkeypatch):
    from axis.application import column_import
    from axis.cli import columnas_etabs_import, columnas_workflow

    calls = []
    monkeypatch.setattr(columnas_etabs_import, "_project", lambda: tmp_path)
    monkeypatch.setattr(column_import, "import_columns", lambda *a, **kw: calls.append((a, kw)) or {"col_props": 1})
    output = columnas_etabs_import.handle_columna_etabs_import(["7", "3", "--bd", "0.6", "--combinaciones", "G"])
    assert calls[0] == ((tmp_path, "7", "3"), {"combinations": ["G"], "bd": "0.6"}) and "props-list" in output
    forwarded = []
    monkeypatch.setattr(columnas_workflow, "handle_columna_etabs_import", lambda args: forwarded.extend(args) or "importado")
    monkeypatch.setattr(columnas_workflow, "handle_columna_diseno", lambda args: "diseñado")
    columnas_workflow.handle_columna_etabs_diseno(["7", "3", "--bd", "0.6"])
    assert forwarded == ["7", "3", "--bd", "0.6"]
