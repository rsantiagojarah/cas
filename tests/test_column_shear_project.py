"""Integración persistente y Word: proyectos temporales y superficies analíticas pequeñas."""
import json
from copy import deepcopy
from docx import Document
import pytest
from test_column_project import prepared
from column_shear_cases import settings
from axis.application.column_design import run_column_design
from axis.application.column_shear import activate_shear, import_shear
from axis.data.column_project import encode_csv, encode_json, load_design, publish, read_inputs
from axis.reportes.column_compact_report import build_compact_report, render_compact_markdown, annex_datasets
from axis.reportes.column_docx import create_column_docx


def configure(project, tables, tmp_path):
    for prop in tables["col_props"]:
        prop.update(h2=25, h3=40)
    for row in tables["col_esfuerzos"]:
        row.update(V2=1, V3=2, T=0, M2=1, M3=1)
    nominal = read_inputs(project)["diagramas"]
    for points in nominal.values():
        for point in points:
            point["m2"] *= .1
            point["m3"] *= .1
    files = {f"elements/{name}.csv": encode_csv(rows) for name, rows in tables.items()}
    files["elements/diagramas.json"] = encode_json(nominal)
    publish(project, files)
    path = tmp_path / "cortante.json"
    path.write_bytes(encode_json(dict(version=1, concrete_type="normal", systems=dict(X="porticos", Y="porticos"),
                                     columns=[settings(unique_name=name, d2_cm=20) for name in ("C1", "C2")])))
    activate_shear(project, path)
    return path


def test_full_design_persists_shear_and_its_verdict_without_changing_the_pm_contract(prepared, tmp_path):
    project, tables = prepared
    configure(project, tables, tmp_path)
    result = run_column_design(project)
    assert result["state"] == "CUMPLE"
    assert result["design_scope"] == "flexocompresion_y_cortante"
    assert len(result["tables"]["resumen_diseno"]) == 2
    assert result == load_design(project)
    assert (project / "results/columnas/cortante.csv").exists()
    assert "resultados_cortante" in annex_datasets(result)


def test_transverse_input_changes_invalidate_the_previous_design(prepared, tmp_path):
    project, tables = prepared
    path = configure(project, tables, tmp_path)
    run_column_design(project)
    config = json.loads(path.read_text())
    config["columns"][0]["fyt"] = 3000
    path.write_bytes(encode_json(config))
    activate_shear(project, path)
    with pytest.raises(ValueError, match="cambiaron"):
        load_design(project)


def test_report_contains_shear_native_equations_and_combined_results_without_recalculating(prepared, tmp_path, monkeypatch):
    project, tables = prepared
    configure(project, tables, tmp_path)
    result = run_column_design(project)
    original = deepcopy(result)
    from axis.columnas import shear

    monkeypatch.setattr(shear, "compute_column_shear", lambda *a, **k: pytest.fail("El reporte no calcula"))
    report = build_compact_report(result)
    output = tmp_path / "cortante.docx"
    create_column_docx(report, output)
    doc = Document(output)
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "Diseño y verificación por cortante" in text
    assert doc.element.xpath(".//m:oMath")
    assert all(section.page_height > section.page_width for section in doc.sections)
    assert "Estribos por columna y piso" in render_compact_markdown(report)
    assert result == original


def test_failed_shear_reimport_does_not_publish_partial_results(prepared):
    project, _ = prepared
    publish(project, {"elements/col_import.json": encode_json(dict(model="modelo.EDB", combinations=["G"]))})
    before = (project / "elements/col_esfuerzos.csv").read_bytes()
    def capture(combos):
        return dict(metadata=dict(model="otro.EDB"))
    with pytest.raises(ValueError, match="otro modelo"):
        import_shear(project, capture=capture)
    assert (project / "elements/col_esfuerzos.csv").read_bytes() == before
