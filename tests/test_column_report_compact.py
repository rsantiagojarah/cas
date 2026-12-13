"""Reportes compactos íntegros y trazables; datos sintéticos y Word sin COM."""
from copy import deepcopy
import csv
import hashlib
import io
import json
from zipfile import ZipFile

import pytest
from docx import Document

from axis.application.column_report import generate_column_report
from axis.cli import columnas_report
from axis.core.exceptions import InvalidInput
from axis.reportes.column_compact_report import annex_datasets, build_compact_report
from axis.reportes.column_docx import create_column_docx
from axis.reportes.column_report_records import referenced
from axis.reportes.column_report_summary import property_groups, issues


@pytest.fixture
def data():
    common = dict(Story="S1", Unique_Name="C1", Step_Type="", Step_Number="")
    forces = [dict(common, Station=s, Output_Case=c, P=p, M2=m2, M3=m3)
              for s, c, p, m2, m3 in ((0, "A", -40, 2, .5), (3, "B", -10, -1, -7))]
    pm = [dict(common, Station=r["Station"], Load_Case=r["Output_Case"], Pu=r["P"], M2=r["M2"], M3=r["M3"],
               Ratio=ratio, Cap_Ultima=20, Cumple="Si", Estado="CUMPLE", Plot_P=r["P"], Plot_M2=r["M2"],
               Plot_M3=r["M3"], Plot_Ratio=ratio, Metodo="simultánea", Design_Cases=[dict(Pu=r["P"], M2=r["M2"], M3=r["M3"], Ratio=ratio)])
          for r, ratio in zip(forces, (.2, .8))]
    props = [dict(common, Ag=1200, h2=30, h3=40, Ix=160000, Iy=90000, Ec=217000, fc=210, fy=4200)]
    bd = [dict(r, Bd=.723456789, Pu_total_tf=-r["P"], Pu_sost_tf=8.123456789, Estado="VERIFICADO",
               Terms=[dict(case="D", P_case_tf=-1.23456789, P_sost_tf=-8.123456789)]) for r in forces]
    delta = [dict(r, Delta_X=x, Delta_Y=y, Estado="VERIFICADO", Bd=.723456789)
             for r, x, y in zip(forces, (1.2, 1.1), (1.01, 1.3))]
    summary = [dict(common, Ratio_Max=.8, Estado="CUMPLE", Cumple="Si")]
    tables = dict(props=props, q=[dict(Story="S1", Direction="X", Q=.04, Classification="Arriostrado", Estado="VERIFICADO")],
                  esbeltez=[], segundo_orden=[dict(common, Direction="X", Estado="VERIFICADO", **{"(k*lu)/r": 40})],
                  cm=[], bd=bd, delta=delta, esfuerzos_finales=forces, momentos_nominales=[], estados_sismicos=[],
                  verificacion_pm=pm, resumen_pm=summary)
    inputs = dict(col_props=props, col_asignaciones=[dict(Unique_Name="C1", Diagrama_Ultimo="SEC")],
                  col_esfuerzos=forces, diagramas={"SEC_ultimo": [dict(p=-100, m2=0, m3=0, angle=0)]},
                  **{"import": {"model": "simulado.EDB", "combinations": ["A", "B"]}})
    return dict(state="CUMPLE", scope="all", through="resumen_pm", schema_version=1, inputs_hash="sintético", inputs=inputs, tables=tables)


def test_governing_point_is_one_saved_hypothesis_not_independent_maxima(data):
    before = deepcopy(data)
    report = build_compact_report(data)
    pm = next(s for s in report["stages"] if s["stage"] == "verificacion_pm")["rows"][0]
    assert (pm["Pu"], pm["M2"], pm["M3"], pm["Caso"], pm["Station"]) == (-10, -1, -7, "C02", 3)
    final = next(s for s in report["stages"] if s["stage"] == "esfuerzos_finales")["rows"][0]
    assert final["Output_Case"] == "B" and final["P"] == -10
    delta = next(s for s in report["stages"] if s["stage"] == "delta")["rows"]
    assert {(r["Delta_X"], r["Delta_Y"]) for r in delta} == {(1.2, 1.01), (1.1, 1.3)}
    assert data == before


def test_equal_sections_group_only_when_all_geometry_and_material_fields_match(data):
    second = dict(data["tables"]["props"][0], Unique_Name="C2")
    data["tables"]["props"].append(second)
    data["inputs"]["col_asignaciones"].append(dict(Unique_Name="C2", Diagrama_Ultimo="SEC"))
    types, mapping = property_groups(data)
    assert len(types) == 1 and types[0]["Cantidad"] == 2 and len(mapping) == 2
    second["Ix"] += .001
    assert len(property_groups(data)[0]) == 2


def test_every_failure_and_pending_occurrence_has_a_trace_in_the_annex(data):
    for row in data["tables"]["verificacion_pm"]:
        row.update(Estado="SIN VERIFICAR", Cumple="SV", Motivo="Referencia de ejes pendiente")
    records = issues(data)
    assert records[0]["Cantidad"] == 2 and records[0]["Refs"] == ["PM-00001", "PM-00002"]
    report = build_compact_report(data)
    assert len(report["issues"]["rows"]) == 1
    assert report["introduction"][0]["rows"][0]["Estado"] == "CUMPLE"  # No sustituye el dictamen guardado.


def test_annex_keeps_all_rows_nested_contributions_and_hypotheses(data):
    result = annex_datasets(data)
    assert len(result["resultados_verificacion_pm"]) == len(data["tables"]["verificacion_pm"])
    assert len(result["bd_contribuciones"]) == 2 and len(result["pm_hipotesis"]) == 2
    assert result["pm_hipotesis"][1]["Parent_Ref"] == "PM-00002"
    assert result["bd_contribuciones"][0]["P_case_tf"] == -1.23456789


def prepared_report(tmp_path, data, monkeypatch):
    source = tmp_path / "results/columnas/diseno.json"
    source.parent.mkdir(parents=True)
    source.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    from axis.application import column_report, column_design

    monkeypatch.setattr(column_report, "load_design", lambda _: deepcopy(data))
    monkeypatch.setattr(column_design, "run_column_design", lambda *a, **k: pytest.fail("Un reporte no ejecuta diseño"))
    return source


def test_export_creates_native_word_and_hash_verified_complete_annex_without_altering_design(tmp_path, data, monkeypatch):
    source = prepared_report(tmp_path, data, monkeypatch)
    before = source.read_bytes()
    figures = lambda *args: ([], [])
    word = lambda parts, path, images, report: create_column_docx(report, path, images)
    output = generate_column_report(tmp_path, "prueba", figure_builder=figures, word_builder=word)
    assert "PASO 9:" in output and source.read_bytes() == before
    root = tmp_path / "results"
    doc = Document(root / "columnas_reporte_prueba.docx")
    assert len(doc.tables) > 10
    assert doc.element.xpath(".//w:tblHeader") and doc.element.xpath(".//w:hyperlink")
    assert all(s.page_width < s.page_height for s in doc.sections)
    assert all("Referencia" not in cell.text for table in doc.tables for cell in table.rows[0].cells)
    assert all("+----" not in p.text for p in doc.paragraphs)
    labels = {cell.text for table in doc.tables for row in table.rows for cell in row.cells}
    assert "Pu [kgf]" in labels and "Pu [tf]" in labels
    folder = root / "columnas_reporte_prueba_anexos"
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["source_sha256"] == hashlib.sha256(before).hexdigest()
    for record in manifest["files"]:
        assert hashlib.sha256((folder / record["file"]).read_bytes()).hexdigest() == record["sha256"]
    with ZipFile(root / "columnas_reporte_prueba_anexos.zip") as archive:
        assert archive.testzip() is None
        assert archive.read(folder.name + "/diseno_completo.json") == before
    text = (folder / "bd_contribuciones.csv").read_text(encoding="utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text)))
    assert len(rows) == 2 and rows[0]["P_case_tf"] == "-1.23456789"


def test_complete_mode_retains_the_legacy_exhaustive_text_and_three_argument_word_contract(tmp_path, data, monkeypatch):
    prepared_report(tmp_path, data, monkeypatch)
    calls = []
    generate_column_report(tmp_path, "anterior", complete=True, figure_builder=lambda *a: ([], []),
                           word_builder=lambda *args: calls.append(args))
    assert len(calls[0]) == 3 and "```text" in calls[0][0][1]
    assert "DESGLOSE DE CONTRIBUCIONES SOSTENIDAS" in calls[0][0][1]


def test_portrait_panels_keep_the_same_signed_pm_case_and_all_its_results(data):
    report = build_compact_report(data)
    sections = [report["cases"], *report["introduction"], *report["stages"], report["issues"]]
    assert all(not section["landscape"] and len(section["columns"]) <= 8 for section in sections)
    assert all(field not in ("Ref", "Referencias") for section in sections for field, _ in section["columns"])
    panels = [section for section in report["stages"] if section["stage"] == "verificacion_pm"]
    assert len(panels) == 2
    first, second = (panel["rows"][0] for panel in panels)
    assert (first["Pu"], first["M2"], first["M3"]) == (-10, -1, -7)
    assert first == second and second["Ratio"] == .8
    assert {field for panel in panels for field, _ in panel["columns"]} >= {"Pu", "M2", "M3", "Cap_Ultima", "Ratio", "Cumple"}
    assert annex_datasets(data)["resultados_verificacion_pm"][0]["Ref"] == "PM-00001"


def test_formal_document_has_technical_content_without_editorial_notes(tmp_path, data):
    report = build_compact_report(data)
    report["warnings"] = ["No se pudo incluir una figura de prueba."]
    path = tmp_path / "formal.docx"
    create_column_docx(report, path)
    doc = Document(path)
    text = "\n".join([*(p.text for p in doc.paragraphs),
                       *(c.text for t in doc.tables for row in t.rows for c in row.cells)]).casefold()
    for phrase in ("observaciones", "aclaraciones", "datos pendientes", "sin incidencias", "guardad", "instantánea",
                   "no se recalculan", "se mantienen los mismos", "no se pudo incluir"):
        assert phrase not in text
    assert "criterios de diseño" in text and "rne e.060" in text and "parámetros y resultados" in text
    assert "no cumple" not in text and "sin verificar" not in text  # No imprime categorías con conteo cero.


@pytest.mark.parametrize("state", ["NO CUMPLE", "SIN VERIFICAR"])
def test_formal_style_preserves_real_failure_and_missing_verification(tmp_path, data, state):
    data["state"] = state
    data["tables"]["resumen_pm"][0].update(Estado=state, Cumple="No" if state == "NO CUMPLE" else "SV")
    for row in data["tables"]["verificacion_pm"]:
        row.update(Estado=state, Cumple="No" if state == "NO CUMPLE" else "SV", Motivo="Dato de evaluación no disponible")
    report = build_compact_report(data)
    path = tmp_path / "estado.docx"
    create_column_docx(report, path)
    doc = Document(path)
    text = "\n".join([*(p.text for p in doc.paragraphs), *(c.text for t in doc.tables for r in t.rows for c in r.cells)])
    assert state in text and "INCUMPLIMIENTOS Y DATOS PENDIENTES" not in text
    assert any(row["Estado"] == state for row in annex_datasets(data)["incidencias"])


@pytest.mark.parametrize("arguments", [["--compacto", "--completo"], ["--desconocido"], ["a", "b"]])
def test_invalid_report_arguments_are_rejected_before_writing(arguments):
    with pytest.raises(InvalidInput):
        columnas_report.handle_columna_report(arguments)
