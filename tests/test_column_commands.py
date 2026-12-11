"""Contratos CLI de propiedades, asignaciones y comandos históricos, sin ETABS real."""
from pathlib import Path
import pytest
from axis.cli import columnas_properties, columnas_properties_bulk, columnas_workflow
from axis.core.database import read_csv
from axis.core.exceptions import InvalidInput
from axis.data.column_project import encode_csv, encode_json, publish


def prepare(project):
    rows = [dict(Story="S1", Unique_Name=un, Station=0.2, Output_Case="G", Step_Type="", P=-10, M2=1, M3=1)
            for un in ("1", "2")]
    publish(project, {"elements/col_esfuerzos.csv": encode_csv(rows)})


def test_individual_and_bulk_commands_use_one_parser_and_find_stories_without_station0(tmp_path, monkeypatch):
    project = tmp_path / "edificio"
    prepare(project)
    monkeypatch.setattr(columnas_properties, "_project", lambda: project)
    monkeypatch.setattr(columnas_properties_bulk, "_project", lambda: project)
    values = ["--dos-inercias", "1", "300", "5000000", "2000000", "1500", "0.5"]
    columnas_properties.handle_columna_props(["1", *values])
    columnas_properties_bulk.handle_columna_props_bulk(["2", "--", *values])
    rows = read_csv(project, "col_props")
    assert len(rows) == 2
    assert {key: value for key, value in rows[0].items() if key != "Unique_Name"} == (
        {key: value for key, value in rows[1].items() if key != "Unique_Name"})
    assert rows[0]["Ag"] == "1500.0" and rows[0]["fc"] == "210"
    assert rows[0]["Story"] == "S1"


def test_ambiguous_or_invalid_properties_never_overwrite_valid_entries(tmp_path, monkeypatch):
    project = tmp_path / "edificio"
    prepare(project)
    monkeypatch.setattr(columnas_properties, "_project", lambda: project)
    columns = ["1", "--dos-inercias", "1", "300", "5000000", "2000000", "1500", "0.5"]
    columnas_properties.handle_columna_props(columns)
    before = (project / "elements/col_props.csv").read_bytes()
    with pytest.raises(InvalidInput):
        columnas_properties.handle_columna_props(["1", *columns[2:]])
    assert (project / "elements/col_props.csv").read_bytes() == before


def test_invalid_default_diagram_does_not_import_or_replace_it_with_the_first(tmp_path, monkeypatch):
    project = tmp_path / "edificio"
    prepare(project)
    publish(project, {"elements/diagramas.json": encode_json({"FIRST_nominal": [1], "FIRST_ultimo": [1]})})
    monkeypatch.setattr(columnas_workflow, "_project", lambda: project)
    monkeypatch.setattr(columnas_workflow, "handle_columna_etabs_import", lambda *a: pytest.fail("No debe importar"))
    with pytest.raises(InvalidInput, match="NO_EXISTE"):
        columnas_workflow.handle_columna_etabs_diseno(["7", "3", "NO_EXISTE"])
    assert read_csv(project, "col_asignaciones") == []


def test_assigning_nonexistent_sections_is_an_error_and_ejes_confirmation_is_explicit(tmp_path, monkeypatch):
    from axis.cli import columnas_assignment
    project = tmp_path / "edificio"
    prepare(project)
    monkeypatch.setattr(columnas_assignment, "_project", lambda: project)
    with pytest.raises(InvalidInput):
        columnas_assignment.handle_columna_asignar(["1", "INEXISTENTE"])
    publish(project, {"elements/diagramas.json": encode_json({"SEC_nominal": [1], "SEC_ultimo": [1]})})
    columnas_assignment.handle_columna_asignar(["1", "SEC"])
    assert read_csv(project, "col_asignaciones")[0]["EjesConfirmados"] == "False"
    columnas_assignment.handle_columna_asignar_bulk(["1", "2", "--", "SEC", "EJES", "90", "0.1", "-0.2"])
    assert all(row["EjesConfirmados"] == "True" and row["Giro"] == "90.0" for row in read_csv(project, "col_asignaciones"))


def test_help_explains_units_scope_new_axes_command_and_property_migration():
    from axis.cli.cli import parse_and_execute
    text = parse_and_execute(["cas", "help", "columna"])
    assert "--dos-inercias" in text and "columna ejes" in text and "--station0" in text
    assert "sin recalcular" in text
