"""Flujo completo con Bd por demanda y reporte desde instantánea; sin COM ni modelos reales."""
from copy import deepcopy
import pytest

from axis.application.column_design import run_column_design
from axis.application.column_import import import_columns
from axis.application.column_properties import update_properties
from axis.cli.columnas_bd_options import extract_bd_options
from axis.columnas.axes import vertical_frame
from axis.columnas.load_combinations import bd_policy_signature
from axis.columnas.validation import property_state
from axis.core.database import read_csv, read_json
from axis.core.exceptions import InvalidInput
from axis.data.column_project import encode_csv, encode_json, load_design, publish
from axis.reportes.column_design_text import render_design


def snapshot(live=0.25):
    cases, forces = [], []
    for station, dead, variable in ((0, 60, 20), (3, 40, 10)):
        for name, pressure in (("D", -dead), ("L", -variable)):
            cases.append(dict(Story="S1", Unique_Name="C1", Station=station, Output_Case=name, Step_Type="",
                              Step_Number="", P=pressure, M2=1, M3=1))
        for name, pressure in (("G", -1.4*dead-1.7*variable), ("H", -0.9*dead)):
            forces.append(dict(Story="S1", Unique_Name="C1", Station=station, Output_Case=name, Step_Type="",
                               Step_Number="", P=pressure, M2=1, M3=1))
    policy = {"live_fraction": live, "case_fractions": {}}
    bd = {"mode": "automatic", "policy": policy, "policy_signature": bd_policy_signature(policy),
          "combinations": {"G": {"type": 0, "members": [dict(kind=0, name="D", factor=1.4), dict(kind=0, name="L", factor=1.7)]},
                           "H": {"type": 0, "members": [dict(kind=0, name="D", factor=0.9)]}},
          "cases": {"D": dict(type=1, fraction=1), "L": dict(type=1, fraction=live)}}
    prop = dict(Story="S1", Unique_Name="C1", k=1, lu=400, Ix=100000, Iy=100000, Ag=1200,
                Ec=200000, fc=210, fy=4200, Bd=None, h2=30, h3=40)
    tables = {"col_props": [property_state(prop)], "col_esfuerzos": forces, "col_casos_bd": cases,
              "col_alturas": [dict(Story="S1", Height=4)],
              "col_story_forces": [dict(Story="S1", Output_Case="SX", P=100, VX=50, VY=0),
                                   dict(Story="S1", Output_Case="SY", P=100, VX=0, VY=50)],
              "col_drifts": [dict(Story="S1", Output_Case=case, Drift=0.001) for case in ("SPX", "SPY")]}
    return dict(tables=tables, frames={"C1": vertical_frame(0)}, bd=bd,
                metadata={"model": "simulado.EDB", "combinations": ["G", "H"]})


def prepare(project):
    points = [dict(angle=angle, p=p, m2=m2*factor, m3=m3*factor)
              for angle, m2, m3 in ((0, 0, 100), (90, 100, 0), (180, 0, -100), (270, -100, 0))
              for p, factor in ((-1000, 0), (0, 1), (1000, 0))]
    assignment = dict(Unique_Name="C1", Diagrama_Nominal="SEC", Diagrama_Ultimo="SEC", EjesConfirmados=True,
                      Giro=0, Origen2=0, Origen3=0)
    publish(project, {"elements/diagramas.json": encode_json({"SEC_nominal": points, "SEC_ultimo": points}),
                      "elements/col_asignaciones.csv": encode_csv([assignment])})


def test_default_native_import_captures_bd_and_reuses_the_saved_live_fraction(tmp_path, monkeypatch):
    from axis.application import column_import
    calls = []

    def capture(combinations, *, bd_policy):
        calls.append(bd_policy)
        return snapshot(bd_policy["live_fraction"])

    monkeypatch.setattr(column_import, "capture_columns", capture)
    import_columns(tmp_path, 7, 3, live_fraction=0.25)
    assert calls == [{"live_fraction": 0.25, "case_fractions": {}}]
    prop = read_csv(tmp_path, "col_props")[0]
    assert prop["Bd_Mode"] == "automatic" and prop["Bd"] == "" and prop["Estado"] == "VERIFICADO"
    import_columns(tmp_path, 7, 3)
    assert calls[1] == calls[0] and read_json(tmp_path, "col_bd.json")["model"] == "simulado.EDB"


def test_full_design_has_distinct_bd_at_each_station_and_combination_and_keeps_the_saved_report(tmp_path):
    prepare(tmp_path)
    import_columns(tmp_path, 7, 3, capture=lambda _: snapshot(), bd="auto", live_fraction=0.25)
    result = run_column_design(tmp_path)
    assert result["state"] == "CUMPLE" and result == load_design(tmp_path)
    assert len(result["tables"]["bd"]) == len(result["tables"]["delta"]) == 4
    values = {(row["Output_Case"], float(row["Station"])): row for row in result["tables"]["bd"]}
    assert values[("G", 0)]["Bd"] == pytest.approx(92.5/118)
    assert values[("G", 3)]["Bd"] == pytest.approx(60.25/73)
    assert values[("H", 0)]["Bd"] == values[("H", 3)]["Bd"] == 1
    report = render_design(result)
    assert all(text in report for text in ("PASO 9:", "DESARROLLO DE Bd", "DESGLOSE", "0.25", "P_sost_tf"))
    assert (tmp_path / "results/columnas/bd.csv").exists()


def test_missing_case_force_blocks_the_affected_combination_and_preserves_every_demand(tmp_path):
    prepare(tmp_path)
    captured = snapshot()
    captured["tables"]["col_casos_bd"] = [row for row in captured["tables"]["col_casos_bd"] if row["Output_Case"] != "L"]
    import_columns(tmp_path, 7, 3, capture=lambda _: captured, bd="auto")
    result = run_column_design(tmp_path)
    assert result["state"] == "SIN VERIFICAR" and len(result["tables"]["verificacion_pm"]) == 4
    rows = result["tables"]["verificacion_pm"]
    assert all(row["Cumple"] == "SV" for row in rows if row["Load_Case"] == "G")
    assert all(row["Cumple"] == "Si" for row in rows if row["Load_Case"] == "H")


def test_manual_override_is_explicit_and_auto_can_be_restored_by_import(tmp_path):
    prepare(tmp_path)
    import_columns(tmp_path, 7, 3, capture=lambda _: snapshot(), bd="auto")
    update_properties(tmp_path, ["C1"], {"Bd": 0.6})
    result = run_column_design(tmp_path)
    assert "bd" not in result["tables"] and result["state"] == "CUMPLE"
    import_columns(tmp_path, 7, 3, capture=lambda _: snapshot())
    assert read_csv(tmp_path, "col_props")[0]["Bd_Mode"] == "manual"
    import_columns(tmp_path, 7, 3, capture=lambda _: snapshot(), bd="auto")
    assert read_csv(tmp_path, "col_props")[0]["Bd_Mode"] == "automatic"
    assert "bd" in run_column_design(tmp_path)["tables"]


def test_manual_zero_is_preserved_and_numeric_bd_clears_old_automatic_case_data(tmp_path):
    import_columns(tmp_path, 7, 3, capture=lambda _: snapshot(), bd=0)
    import_columns(tmp_path, 7, 3, capture=lambda _: snapshot())
    prop = read_csv(tmp_path, "col_props")[0]
    assert prop["Bd_Mode"] == "manual" and float(prop["Bd"]) == 0
    import_columns(tmp_path, 7, 3, capture=lambda _: snapshot(), bd=0.6)
    assert read_csv(tmp_path, "col_casos_bd") == []
    assert read_json(tmp_path, "col_bd.json")["mode"] == "manual"


def test_changed_criterion_invalidates_saved_design_and_cannot_relabel_old_case_fractions(tmp_path):
    prepare(tmp_path)
    import_columns(tmp_path, 7, 3, capture=lambda _: snapshot(), bd="auto")
    run_column_design(tmp_path)
    data = read_json(tmp_path, "col_bd.json")
    data["policy"]["live_fraction"] = 0.5
    publish(tmp_path, {"elements/col_bd.json": encode_json(data)})
    with pytest.raises(ValueError, match="cambiaron"):
        load_design(tmp_path)
    result = run_column_design(tmp_path)
    assert result["state"] == "SIN VERIFICAR"
    assert all(row["Estado"] == "SIN VERIFICAR" for row in result["tables"]["bd"])


def test_bd_cli_options_are_shared_and_validate_ambiguity():
    args, values, forwarded = extract_bd_options(["7", "3", "--bd", "auto", "--fraccion-viva", "0.25",
                                                  "--fraccion-caso", "ALMACEN=0.8,TRANSITORIA=0"])
    assert args == ["7", "3"] and values["bd"] == "auto"
    assert values["case_fractions"] == {"ALMACEN": "0.8", "TRANSITORIA": "0"}
    assert forwarded[:4] == ["--bd", "auto", "--fraccion-viva", "0.25"]
    for args in (["--bd"], ["--fraccion-viva", "0.25", "--fraccion-viva", "0.5"], ["--fraccion-caso", "X=1,X=0"]):
        with pytest.raises(InvalidInput):
            extract_bd_options(args)


def test_bad_criterion_never_calls_etabs_or_changes_the_project(tmp_path):
    before = list(tmp_path.iterdir())
    for options in (dict(live_fraction=25), dict(bd=0.6, live_fraction=0.25)):
        with pytest.raises(ValueError):
            import_columns(tmp_path, capture=lambda _: pytest.fail("No debe capturar"), **options)
        assert list(tmp_path.iterdir()) == before


def test_new_criterion_options_reach_import_and_the_combined_cli_workflow(tmp_path, monkeypatch):
    from axis.application import column_import
    from axis.cli import columnas_etabs_import, columnas_workflow

    received = []
    monkeypatch.setattr(columnas_etabs_import, "_project", lambda: tmp_path)
    monkeypatch.setattr(column_import, "import_columns", lambda *a, **kw: received.append(kw) or {"col_casos_bd": 2})
    args = ["7", "3", "--bd", "auto", "--fraccion-viva", "0.25", "--fraccion-caso", "ALMACEN=0.8"]
    columnas_etabs_import.handle_columna_etabs_import(args)
    assert received == [{"combinations": None, "bd": "auto", "live_fraction": "0.25", "case_fractions": {"ALMACEN": "0.8"}}]
    forwarded = []
    monkeypatch.setattr(columnas_workflow, "handle_columna_etabs_import", lambda a: forwarded.extend(a) or "importado")
    monkeypatch.setattr(columnas_workflow, "handle_columna_diseno", lambda a: "diseñado")
    columnas_workflow.handle_columna_etabs_diseno(args)
    assert forwarded == args


def test_restoring_auto_does_not_modify_properties_of_elements_outside_the_capture(tmp_path):
    from axis.application.column_bd import attach_bd

    captured = snapshot()
    untouched = dict(captured["tables"]["col_props"][0], Unique_Name="OTHER", Bd=0.4, Bd_Mode="manual")
    captured["tables"]["col_props"].append(untouched)
    attach_bd(captured, [untouched], {"model": "simulado.EDB"}, reset=True)
    assert captured["tables"]["col_props"][-1] == untouched


def test_saved_criterion_from_another_model_requires_an_explicit_new_declaration(tmp_path):
    from axis.columnas.sustained import compute_bd

    import_columns(tmp_path, 7, 3, capture=lambda _: snapshot(), bd="auto", live_fraction=0.25)
    captured = snapshot()
    captured["metadata"]["model"] = "otro.EDB"
    import_columns(tmp_path, 7, 3, capture=lambda _: deepcopy(captured), bd="auto")
    context = read_json(tmp_path, "col_bd.json")
    assert "otro modelo" in context["error"]
    factors = compute_bd(read_csv(tmp_path, "col_esfuerzos"), read_csv(tmp_path, "col_props"),
                         context, read_csv(tmp_path, "col_casos_bd"))
    assert all(row["Estado"] == "SIN VERIFICAR" for row in factors)
    import_columns(tmp_path, 7, 3, capture=lambda _: deepcopy(captured), bd="auto", live_fraction=0.25)
    assert "error" not in read_json(tmp_path, "col_bd.json")
