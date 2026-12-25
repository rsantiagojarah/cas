"""Diseño integrado de columnas, archivos coherentes y reportes sin recalcular."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from axis.application.column_design import run_column_design
from axis.application.column_import import import_columns
from axis.columnas.axes import vertical_frame
from axis.core.database import read_csv
from axis.core.exceptions import InvalidInput
from axis.data.column_project import encode_csv, encode_json, load_design, publish, read_inputs
from axis.reportes.column_design_text import render_design


@pytest.fixture
def prepared(tmp_path):
    project = tmp_path / "edificio"
    points = [dict(angle=a, p=p, m2=m2*f, m3=m3*f)
              for a, m2, m3 in ((0, 0, 100), (90, 100, 0), (180, 0, -100), (270, -100, 0))
              for p, f in ((-1000, 0), (0, 1), (1000, 0))]
    forces = [dict(Story="S1", Unique_Name=un, Station=station, Output_Case="G", Step_Type="", P=-10,
                   M2=1, M3=200 if un == "C2" and station == 3 else 1)
              for un in ("C1", "C2") for station in (0, 3)]
    props = [dict(Story="S1", Unique_Name=un, k=1, lu=300, Ix=1000000, Iy=1000000, Ag=1000,
                  Ec=200000, Bd=0.5, fc=210, fy=4200) for un in ("C1", "C2")]
    assignments = [dict(Unique_Name=un, Diagrama_Nominal="SEC", Diagrama_Ultimo="SEC", EjesConfirmados=True,
                        Giro=0, Origen2=0, Origen3=0) for un in ("C1", "C2")]
    tables = {
        "col_esfuerzos": forces, "col_props": props, "col_asignaciones": assignments,
        "col_factor_r": [dict(R_X=7, R_Y=3)],
        "col_story_forces": [dict(Story="S1", Output_Case="SX", P=100, VX=50, VY=0),
                             dict(Story="S1", Output_Case="SY", P=100, VX=0, VY=50)],
        "col_drifts": [dict(Story="S1", Output_Case=case, Drift=0.001) for case in ("SPX", "SPY")],
        "col_alturas": [dict(Story="S1", Height=3)],
    }
    files = {f"elements/{name}.csv": encode_csv(rows) for name, rows in tables.items()}
    files["elements/diagramas.json"] = encode_json({"SEC_nominal": points, "SEC_ultimo": points})
    files["elements/col_ejes.json"] = encode_json({un: vertical_frame(0) for un in ("C1", "C2")})
    files["elements/col_import.json"] = encode_json({"combinations": ["G"]})
    publish(project, files)
    return project, tables


def test_full_design_checks_top_station_and_saves_the_governing_case(prepared):
    project, _ = prepared
    result = run_column_design(project)
    assert result["state"] == "NO CUMPLE"
    assert len(result["tables"]["verificacion_pm"]) == 4
    summary = {row["Unique_Name"]: row for row in result["tables"]["resumen_pm"]}
    assert summary["C1"]["Cumple"] == "Si"
    assert summary["C2"]["Cumple"] == "No" and float(summary["C2"]["Station"]) == 3
    assert result == load_design(project)
    text = render_design(result)
    assert all(f"PASO {i}:" in text for i in range(1, 10))
    assert "1/2 columnas cumplen" in text


def test_station0_is_explicitly_partial_and_cannot_approve_the_complete_column(prepared):
    project, _ = prepared
    result = run_column_design(project, scope="station0")
    assert len(result["tables"]["verificacion_pm"]) == 2
    assert result["state"] == "SIN VERIFICAR"
    assert all(row["Cumple"] == "SV" for row in result["tables"]["resumen_pm"])


@pytest.mark.parametrize("missing", ["col_props", "col_asignaciones", "axes"])
def test_missing_inputs_never_remove_columns_or_reuse_an_old_pass(prepared, missing):
    project, tables = prepared
    run_column_design(project)
    name = "elements/col_ejes.json" if missing == "axes" else f"elements/{missing}.csv"
    content = encode_json({}) if missing == "axes" else encode_csv(tables[missing][:1])
    publish(project, {name: content})
    result = run_column_design(project)
    summary = result["tables"]["resumen_pm"]
    assert len(summary) == 2 and any(row["Cumple"] == "SV" for row in summary)
    assert len(result["tables"]["verificacion_pm"]) == 4


def test_data_edits_make_previous_results_unavailable_until_recalculation(prepared):
    project, tables = prepared
    run_column_design(project)
    tables["col_props"][0]["lu"] = 600
    publish(project, {"elements/col_props.csv": encode_csv(tables["col_props"])})
    with pytest.raises(ValueError, match="cambiaron"):
        load_design(project)


def test_failed_import_preserves_all_previous_tables_and_results(prepared):
    project, _ = prepared
    run_column_design(project)
    before = {path.relative_to(project): path.read_bytes() for path in project.rglob("*") if path.is_file()}

    def incomplete(combinations):
        return {"tables": {"col_esfuerzos": [{"Story": "OTRO"}]}, "frames": {}, "metadata": {}}

    with pytest.raises(ValueError, match="incompleta"):
        import_columns(project, capture=incomplete)
    assert before == {path.relative_to(project): path.read_bytes() for path in project.rglob("*") if path.is_file()}


def test_storage_rolls_back_if_a_later_file_cannot_be_published(prepared, monkeypatch):
    project, _ = prepared
    before = (project / "elements/col_props.csv").read_bytes()
    from axis.data import column_project
    replace = column_project.os.replace
    counter = []

    def failing(source, destination):
        counter.append(destination)
        if len(counter) == 2:
            raise OSError("Fallo de escritura simulado")
        return replace(source, destination)

    monkeypatch.setattr(column_project.os, "replace", failing)
    with pytest.raises(OSError):
        publish(project, {"elements/col_props.csv": b"nuevo", "elements/extra.csv": b"otro"})
    assert (project / "elements/col_props.csv").read_bytes() == before
    assert not (project / ".columnas.lock").exists()
    assert not (project / "elements/extra.csv").exists()


def test_report_consumes_the_saved_result_and_keeps_its_verdict(prepared, monkeypatch):
    project, _ = prepared
    run_column_design(project)
    original = (project / "results/columnas/diseno.json").read_bytes()
    from axis.cli import columnas_report
    from axis.application import column_design
    monkeypatch.setattr(columnas_report, "_project", lambda: project)
    monkeypatch.setattr(column_design, "run_column_design", lambda *a, **k: pytest.fail("El reporte no debe recalcular"))
    monkeypatch.setattr(columnas_report, "_imagenes_diagramas_columnas", lambda *a: ([], []))
    monkeypatch.setattr(columnas_report, "_generar_docx_columnas", lambda *a: None)
    output = columnas_report.handle_columna_report([])
    assert "PASO 9:" in output and "REPORTE DE DISEÑO DE COLUMNAS E.060" in output
    assert (project / "results/columnas/diseno.json").read_bytes() == original
    assert (project / "results/columnas_reporte_general.md").exists()


def test_numerical_or_axes_failures_propagate_without_treating_pending_as_a_pass(prepared):
    project, tables = prepared
    tables["col_props"][0]["Iy"] = 0
    publish(project, {"elements/col_props.csv": encode_csv(tables["col_props"])})
    result = run_column_design(project)
    row = next(r for r in result["tables"]["resumen_pm"] if r["Unique_Name"] == "C1")
    assert row["Cumple"] == "SV" and row["Motivo"]


def test_duplicate_properties_do_not_silently_choose_the_last_section(prepared):
    project, tables = prepared
    tables["col_props"].append(dict(tables["col_props"][0], Iy=9000000))
    publish(project, {"elements/col_props.csv": encode_csv(tables["col_props"])})
    result = run_column_design(project)
    row = next(r for r in result["tables"]["resumen_pm"] if r["Unique_Name"] == "C1")
    assert row["Cumple"] == "SV" and "duplicadas" in row["Motivo"]


def test_a_bad_station_does_not_lose_its_pending_state_in_later_steps(prepared):
    project, tables = prepared
    tables["col_esfuerzos"][0]["Station"] = "estación desconocida"
    publish(project, {"elements/col_esfuerzos.csv": encode_csv(tables["col_esfuerzos"])})
    result = run_column_design(project)
    rows = [r for r in result["tables"]["verificacion_pm"] if r["Unique_Name"] == "C1"]
    assert rows and all(row["Cumple"] == "SV" for row in rows)
