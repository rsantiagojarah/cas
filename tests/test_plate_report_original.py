"""El Word conserva las tablas del flujo original y consume únicamente resultados."""

import copy
from datetime import datetime, timezone
import pandas as pd
import pytest
from docx import Document
from axis.application.plate_design import design_plates
from axis.data.plate_results import export_tables
from axis.reportes.plate_report import create_plate_report
from axis.sections.models import Section, Bar
from axis.sections.fibers import FiberSection
from axis.reportes.wall_text import WallText
from axis.reportes.plate_ascii_loads import demand_tables


@pytest.fixture
def result(monkeypatch):
    outline = ((-60, -12.5), (60, -12.5), (60, 12.5), (-60, 12.5))
    bars = tuple(Bar(x, y, 1.6, f"{x}:{y}", "web_bars") for x in (-55, -30, 0, 30, 55) for y in (-8, 8))
    engine = FiberSection(Section("S", ((outline, ()),), bars, 210, 4200), 20)
    config = dict(combinations=["SX"], sections={"S": {}}, walls=[dict(
        pier="W", axes=dict(confirmed=True, rotation_deg=0, d2_m=0, d3_m=0),
        stories=[dict(name="Level A", section="S", height_cm=300, elevation_cm=300)],
        checks=dict(reinforcement_mode="design", R=7, joint_mu=1, webs=[dict(axis=2, length_cm=120, thickness_cm=25)]))])
    records = []
    for location in ("Top", "Bottom"):
        for step, p, v, m in (("Max", -10, 20, 30), ("Min", -60, -25, -40)):
            records.append(dict(Story="Level A", Pier="W", Location=location, P=p, V2=v, V3=0, T=0, M2=0, M3=m,
                                **{"Output Case": "SX", "Step Type": step, "Step Number": None}))
    def saved_capacity(engine, force, settings, surface, cache, accuracy, row):
        row.update(radial_ratio=.5, c_nominal=dict(c_cm=30, normal_angle_deg=0, moment_tf_m=60),
                   capacity_design=dict(moment_tf_m=50), neutral_at_demand=dict(evaluated=False))
        row["checks"].extend([dict(name=name, state="CUMPLE", demand=30, capacity=50, unit="tf m", note="")
                              for name in ("Interacción PMM", "Agrietamiento")])
    monkeypatch.setattr("axis.muros.plate_cases.flexural_checks", saved_capacity)
    bundle = dict(engine=engine, surface=object(), capacity_cache={})
    walls = design_plates(config, pd.DataFrame(records), dict(kind="csv"), {"S": bundle})
    return dict(title="Diseño completo", created_utc=datetime.now(timezone.utc).isoformat(), state=walls[0]["state"],
                conventions="P<0 compresión; tf y tf m.", method="Fibras E.060", config=config,
                source=dict(kind="csv", path="offline.csv", original_units=dict(force="tf", length="m"), captured_utc="2026-12-09"),
                preliminary=dict(rows=[], errors=[]), stage="verify", walls=walls, sections={})


def test_original_design_tables_and_required_steel_are_present_without_recalculating(result, tmp_path, monkeypatch):
    before = copy.deepcopy(result)

    def forbidden(*args, **kwargs):
        raise AssertionError("The report must only consume the saved result")

    monkeypatch.setattr("axis.muros.shear.design_shear", forbidden)
    monkeypatch.setattr("axis.sections.surface.moment_capacity", forbidden)
    report = create_plate_report(result, tmp_path)
    doc = Document(report)
    text = "\n".join(paragraph.text for paragraph in doc.paragraphs)
    positions = []
    for number in ("1", "2", "3", "4", "5", "5A", "5B", "6", "7", "8", "9A", "9B", "8C", "8D", "9"):
        positions.append(text.index(f"TABLA {number}:"))
    assert positions == sorted(positions)
    assert "CORTE POR FRICCIÓN" in text and "ACERO DISTRIBUIDO MÍNIMO" in text
    assert "Datos de la corrida" not in text and "ANEXO:" not in text
    assert "SHA-256" not in text and "results.json" not in text and "malla convergente" not in text
    assert "c demanda" not in text
    assert "Step Type=" not in text
    assert "=" * 70 in text and "+====" in text and "|" in text
    assert "|  T  |" in text
    assert not doc.tables
    assert doc.sections[0].page_width.cm == pytest.approx(21, abs=0.01)
    assert doc.sections[0].page_height.cm == pytest.approx(29.7, abs=0.01)
    assert doc.sections[0].left_margin.inches == pytest.approx(1)
    assert doc.sections[0].right_margin.inches == pytest.approx(1)
    assert doc.paragraphs[0].runs[0].font.name == "Arial Narrow"
    assert doc.paragraphs[0].runs[0].font.size.pt == 14
    assert doc.paragraphs[1].runs[0].font.name == "Arial Narrow"
    assert doc.paragraphs[1].runs[0].font.size.pt == 12
    assert doc.paragraphs[2].runs[0].font.name == "Consolas"
    assert doc.paragraphs[2].runs[0].font.size.pt == 9
    assert "TABLA 1: SOLICITACIONES" in (tmp_path / "reporte_placas.txt").read_text(encoding="utf-8")
    assert "```text\n" in (tmp_path / "reporte_placas.md").read_text(encoding="utf-8")
    assert result == before
    evaluated = next(c for c in result["walls"][0]["stories"][0]["cases"] if not c.get("reference_only"))
    assert "As_h_cm2_per_m" in evaluated["webs"][0]
    no_border = copy.deepcopy(result)
    story = no_border["walls"][0]["stories"][0]
    story["checks"] = [item for item in story["checks"] if item["name"] != "Extensión vertical del borde"]
    for case in story["cases"]:
        if case.get("boundary"):
            case["boundary"]["requires"] = False
    updated = Document(create_plate_report(no_border, tmp_path))
    assert "Requiere elemento de borde: NO" in "\n".join(p.text for p in updated.paragraphs)


def test_each_original_stage_and_digital_design_annex_is_preserved(result, tmp_path):
    story = result["walls"][0]["stories"][0]
    assert {stage["name"] for stage in story["workflow"]} == {
        "Carga axial", "Interacción por fibras", "Espesor", "Acero horizontal", "Acero vertical", "Cortante",
        "Deslizamiento y juntas", "Elementos de borde", "Agrietamiento",
    }
    evaluated = [case for case in story["cases"] if not case.get("reference_only")]
    assert all(case.get("radial_ratio") is not None for case in evaluated)
    assert all(case["envelope_design"]["evaluations"] >= 4 for case in evaluated)
    export_tables(tmp_path, result)
    for name in ("cortante", "acero_distribuido", "juntas", "carga_axial", "bordes", "agrietamiento"):
        assert (tmp_path / f"{name}.csv").stat().st_size > 20
    shear = pd.read_csv(tmp_path / "cortante.csv")
    assert len(shear) == 2 and set(shear["combination"]) == {"SX"}
    assert "Vc_alpha_c" in shear and "rho_h_required" in shear


def test_recovered_original_grid_keeps_the_reference_headers_and_column_order():
    report = WallText()
    report.original_table("1", [["Story4", "MEX-1", "1.4CM+1.7CV", -12.66, -0.59, 0.39, -0.06, -0.07, 0.06]])
    assert report.text() == (
        "+--------+---------+-------------+--------+-------+------+-------+-------+------+\n"
        "|  Piso  |  Placa  |    Comb.    |   Pu   |  V2   |  M3  |  V3   |  M2   |  T   |\n"
        "+========+=========+=============+========+=======+======+=======+=======+======+\n"
        "| Story4 |  MEX-1  | 1.4CM+1.7CV | -12.66 | -0.59 | 0.39 | -0.06 | -0.07 | 0.06 |\n"
        "+--------+---------+-------------+--------+-------+------+-------+-------+------+"
    )


def test_capacity_table_uses_the_surface_basis_and_keeps_native_etabs_values_in_table_one(result):
    wall = copy.deepcopy(result["walls"][0])
    case = next(c for c in wall["stories"][0]["cases"] if not c.get("reference_only"))
    case["raw_force"].update(P=-10, M2=0, M3=10)
    case["force"].update(P=-10, M2=7, M3=9)
    case.pop("design_force", None)
    wall["stories"][0]["cases"] = [case]
    report = WallText()
    demand_tables(report, wall, {})
    native, transformed = report.text().split("TABLA 2:", 1)
    def row_cells(text):
        row = next(line for line in text.splitlines() if line.startswith("|") and "Level A" in line)
        return [cell.strip() for cell in row.split("|")[1:-1]]
    assert row_cells(native)[5] == "10" and row_cells(native)[7] == "0"
    assert row_cells(transformed)[2:5] == ["-10", "7", "9"]


def test_word_keeps_only_the_original_interaction_figure(result, tmp_path, monkeypatch):
    from PIL import Image
    paths = [tmp_path / f"figure_{i}.png" for i in range(3)]
    for i, path in enumerate(paths):
        Image.new("RGB", (2, 2), (i * 80, 0, 0)).save(path)
    monkeypatch.setattr("axis.reportes.plate_report.figures", lambda data, output: {"S1": tuple(paths)})
    doc = Document(create_plate_report(result, tmp_path))
    assert len(doc.inline_shapes) == 1
    assert doc.paragraphs[-3].text == "Superficie de interacción – S1"
    image_part = doc.part.related_parts[doc.inline_shapes[0]._inline.graphic.graphicData.pic.blipFill.blip.embed]
    assert image_part.blob == paths[1].read_bytes()
