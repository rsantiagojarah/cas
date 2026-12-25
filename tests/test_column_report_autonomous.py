"""Memoria comprobable con geometría y resultados sintéticos, sin modelos reales."""
from copy import deepcopy
import math

from docx import Document
import pytest

from axis.reportes.column_compact_report import build_compact_report, render_compact_markdown
from axis.reportes.column_docx import create_column_docx
from axis.reportes.column_report_audit import matching, radial_result
from axis.reportes.column_report_case import case_content
from axis.reportes.section_drawing import write_catalog_images


@pytest.fixture
def sample():
    common = dict(Story="S1", Unique_Name="C1", Output_Case="ENV", Station="0.0", Step_Number="")
    forces = [dict(common, Step_Type=step, P=p, M2=m2, M3=m3)
              for step, p, m2, m3 in (("Max", -10, 2, 3), ("Min", -20, -4, -6))]
    props = [dict(Story="S1", Unique_Name="C1", h2=40, h3=30, Ag=1200, Ix=90000, Iy=160000,
                  Ec=210000, fc=210, fy=4200, k2=1, k3=1, lu2=300, lu3=300)]
    delta = [dict(row, Pu=20000, Bd=.5, Pu_sost_tf=10, EI_X=1e9, EI_Y=2e9, Pc_X=1e5, Pc_Y=2e5,
                  Cm_X=1, Cm_Y=1, Delta_X=1.2, Delta_Y=1.3, Governing_Step="Min",
                  Min_Ecc_M2_m=.024, Min_Ecc_M3_m=.027, Estado="VERIFICADO") for row in forces]
    bd = [dict(row, Pu_total_tf=-row["P"], Pu_sost_tf=10, Bd=10/-row["P"], Estado="VERIFICADO",
               Terms=[dict(case="D", combination_factor=1, sustained_fraction=1, P_case_tf=-10, P_sost_tf=-10)]) for row in forces]
    final = [dict(row, M2_Min_tf_m=.6, M3_Min_tf_m=.7, Estado="VERIFICADO") for row in forces]
    pm = [dict(row, Load_Case="ENV", Pu=-20, M2=-7.2, M3=5.2, Ratio=ratio, Cap_Ultima=12,
               Metodo="cota rectangular de diseño Max/Min", Estado="CUMPLE", Cumple="Si",
               Design_Cases=[dict(Pu=-20, M2=-7.2, M3=5.2, Ratio=ratio)],
               Fibers=dict(checks=[dict(name="Precisión radial", demand=.002, capacity=.01, ok=True)]))
          for row, ratio in zip(forces, (.8, .7))]
    orders = [dict(Story="S1", Unique_Name="C1", Direction=axis, I=inertia, r=10, k=1, lu=300,
                   Estado="VERIFICADO", Ignorar_2do_Orden="No", **{"(k*lu)/r": 30, "M1/M2": 1, "34-12(M1/M2)": 22})
              for axis, inertia in (("X", 160000), ("Y", 90000))]
    definition = dict(regions=[[[[-20, -15], [20, -15], [20, 15], [-20, 15]],
                                [[[-2, -2], [2, -2], [2, 2], [-2, 2]]]]],
                      bars=[dict(x=-10, y=-10, diameter=1.6), dict(x=10, y=10, diameter=1.6)], fc=210, fy=4200, es=2000000)
    bundle = dict(definition=definition, properties=dict(area_cm2=1184, steel_cm2=2*math.pi*.8**2, centroid_cm=[0, 0]),
                  cad=dict(path="detalle.dxf"), algorithm="whitney-e060-v2",
                  surface_accuracy={kind: dict(tolerance=.01, estimated_relative_error=.005, converged=True, angles=48, stations=80)
                                    for kind in ("nominal", "ultimate")})
    inputs = dict(col_props=props, col_esfuerzos=forces, fibers=dict(sections={"SEC": bundle}),
                  col_asignaciones=[dict(Unique_Name="C1", Diagrama_Ultimo="SEC", Giro=90, Origen2=.1, Origen3=-.2)],
                  **{"import": dict(model="modelo.EDB", combinations=["ENV"])})
    tables = dict(props=props, q=[dict(Story="S1", Direction="X", Pu=100, Vus=20, Drift_R=.004, Q=.02,
                                    Classification="Arriostrado", Estado="VERIFICADO")],
                  esbeltez=[], segundo_orden=orders, cm=[], bd=bd, delta=delta, esfuerzos_finales=final,
                  momentos_nominales=[], estados_sismicos=[], verificacion_pm=pm,
                  resumen_pm=[dict(Story="S1", Unique_Name="C1", Estado="CUMPLE", Ratio_Max=.8, Cumple="Si")])
    return dict(state="CUMPLE", scope="all", inputs=inputs, tables=tables)


def test_body_reads_saved_data_without_calling_structural_engines(sample, monkeypatch):
    import axis.sections.fibers
    import axis.interaction

    fail = lambda *a, **kw: pytest.fail("El informe no consulta capacidades ni ejecuta fibras")
    monkeypatch.setattr(axis.sections.fibers, "FiberSection", fail)
    monkeypatch.setattr(axis.interaction, "InteractionSurface", fail)
    before = deepcopy(sample)
    body = build_compact_report(sample)["autonomous"]
    assert sample == before
    metadata = {row["Parametro"]: row["Valor"] for row in body["metadata"]["rows"]}
    assert metadata["Filas de esfuerzos importadas"] == "2"
    assert metadata["Filas P–M2–M3 evaluadas"] == "2 / 2"
    assert len(body["cases"]) == 1


def test_chain_keeps_both_envelope_ends_and_uses_its_saved_magnification_source(sample):
    item = build_compact_report(sample)["autonomous"]["cases"][0]
    assert {row["Step_Type"] for row in item["raw"]} == {"Max", "Min"}
    assert item["source"]["Step_Type"] == "Max"
    assert item["bd"]["Step_Type"] == "Min" and item["bd"]["Bd"] == .5
    assert item["assignment"]["Giro"] == 90
    assert (item["source"]["Pu"], item["source"]["M2"], item["source"]["M3"]) == (-20, -7.2, 5.2)
    assert item["radial"] == dict(t=1.25, P_radial=-25, M2_radial=-9, M3_radial=6.5)
    assert "M2CAD=cosθ" in "\n".join(part.get("text", "") for part in case_content(item))


def test_matching_normalizes_station_numbers_but_never_uses_an_unrelated_case(sample):
    target = dict(sample["inputs"]["col_esfuerzos"][0], Station=0)
    rows = [dict(target, Station="0.000000000"), dict(target, Output_Case="OTHER")]
    assert len(matching(rows, target)) == 1
    sample["tables"]["delta"].clear()
    item = build_compact_report(sample)["autonomous"]["cases"][0]
    assert item["delta"] == {} and item["bd"]["Step_Type"] == "Max"


def test_catalog_preserves_holes_each_bar_and_distinguishes_longitudinal_cover(sample):
    item = build_compact_report(sample)["autonomous"]["catalog"][0]
    assert len(item["contours"]) == 2 and len(item["bars"]) == 2
    assert item["bars"][0] == dict(Barra="B1", x=-10, y=-10, Diametro=16, Area=math.pi*.8**2)
    parameters = {r["Parametro"]: r["Valor"] for r in item["parameters"]}
    assert parameters["Distancia libre mínima concreto–barra longitudinal [cm]"] == pytest.approx(4.2)
    assert not any("estribo" in name.casefold() for name in parameters)


def test_axes_with_different_governing_delta_keep_separate_cases_and_stations(sample):
    sample["tables"]["delta"][0].update(Delta_X=1.8, Delta_Y=1.1)
    sample["tables"]["delta"][1].update(Delta_X=1.2, Delta_Y=1.9, Station=3)
    rows = build_compact_report(sample)["autonomous"]["matrices"][2]["rows"]
    assert [(r["Eje"], r["Delta"], r["Station"], r["Caso"]) for r in rows] == [
        ("X (M3)", 1.8, "0.0", "C01 Max"), ("Y (M2)", 1.9, 3, "C01 Min")]


def test_axis_correspondence_never_groups_different_rotations_or_model_bases(sample):
    sample["tables"]["props"].append(dict(sample["tables"]["props"][0], Unique_Name="C2"))
    sample["inputs"]["col_asignaciones"].append(dict(sample["inputs"]["col_asignaciones"][0], Unique_Name="C2", Giro=0))
    sample["inputs"]["axes"] = {name: dict(matrix=[0, 1, 0, 0, 0, 1, 1, 0, 0]) for name in ("C1", "C2")}
    rows = build_compact_report(sample)["autonomous"]["axes"]["rows"]
    assert len(rows) == 2 and {row["Giro"] for row in rows} == {0, 90}
    assert {row["Columnas"] for row in rows} == {"S1: C1", "S1: C2"}
    assert all(row["Global2"] == "1, 0, 0" and row["Global3"] == "0, 1, 0" for row in rows)


@pytest.mark.parametrize("ratio", [None, 0, "inf"])
def test_no_radial_point_is_fabricated_without_a_finite_nonzero_ratio(ratio):
    assert radial_result(dict(Ratio=ratio, Pu=-10, M2=2, M3=3)) == {}


@pytest.mark.parametrize("state", ["NO CUMPLE", "SIN VERIFICAR"])
def test_actual_results_and_evaluation_condition_remain_in_the_body(sample, state):
    sample["state"] = state
    sample["tables"]["resumen_pm"][0]["Estado"] = state
    for row in sample["tables"]["verificacion_pm"]:
        row.update(Estado=state, Motivo="Dominio de capacidad no cubierto")
    report = build_compact_report(sample)
    text = render_compact_markdown(report)
    assert state in text and "Dominio de capacidad no cubierto" in text
    assert "observaciones" not in text.casefold()


def test_word_is_self_contained_without_annex_links_and_has_portrait_native_tables(tmp_path, sample):
    report = build_compact_report(sample)
    write_catalog_images(report, tmp_path, "test")
    target = tmp_path / "memoria.docx"
    create_column_docx(report, target)
    doc = Document(target)
    text = "\n".join([*(p.text for p in doc.paragraphs), *(c.text for t in doc.tables for r in t.rows for c in r.cells)])
    assert len(doc.inline_shapes) == 1 and doc.element.xpath(".//w:tblHeader")
    assert all(s.page_width < s.page_height for s in doc.sections)
    assert "Intersección radial" in text and "Contribuciones de carga sostenida" in text and "Coordenadas de barras" in text
    math_text = "".join(doc.element.xpath(".//m:t/text()"))
    assert "−25" in math_text and "Pu [kgf]" in text and "Pu [tf]" in text
    assert "0.003" in math_text and "0.85" in math_text and "f’c" in math_text
    assert all("Referencia" not in cell.text for table in doc.tables for cell in table.rows[0].cells)


def test_compact_matrices_keep_whole_demand_and_independent_directional_sources(sample):
    from axis.reportes.column_report_review import demand_matrix, stability_matrix

    sample["tables"]["delta"][0].update(Delta_X=1.8, Delta_Y=1.1)
    sample["tables"]["delta"][1].update(Delta_X=1.2, Delta_Y=1.9, Station=3)
    before = deepcopy(sample)
    body = build_compact_report(sample)["autonomous"]
    demand = demand_matrix(body)["rows"][0]
    assert (demand["Pu"], demand["M2"], demand["M3"], demand["Cap_Ultima"], demand["Ratio"]) == (-20, -7.2, 5.2, 12, .8)
    stability = stability_matrix(body)["rows"][0]
    assert "1.8\nC01 Max; s=0 m" == stability["Delta_X"]
    assert "1.9\nC01 Min; s=3 m" == stability["Delta_Y"]
    assert sample == before


def test_condensed_case_uses_recorded_parameters_and_retains_unknowns(sample):
    from axis.reportes.column_report_review import case_parameters

    item = build_compact_report(sample)["autonomous"]["cases"][0]
    rows = {row["Parametro"]: row for row in case_parameters(item)["rows"]}
    assert rows["EI"]["X"] == "1,000,000,000" and rows["EI"]["Y"] == "2,000,000,000"
    assert rows["δ adoptado"]["X"] == "1.2" and rows["δ adoptado"]["Y"] == "1.3"
    assert rows["Excentricidad mínima"]["X"] == "0.027" and rows["Excentricidad mínima"]["Y"] == "0.024"
    item["orders"].pop("Y")
    assert case_parameters(item)["rows"][1]["Y"] == "NO REGISTRADO"


def test_primary_case_selection_and_detail_do_not_hide_incomplete_checks(sample):
    from axis.reportes.column_report_review import ordered_cases, full_development, precision_table

    item = build_compact_report(sample)["autonomous"]["cases"][0]
    higher, unknown = deepcopy(item), deepcopy(item)
    higher["source"]["Ratio"] = .9
    unknown["source"].update(Estado="SIN VERIFICAR", Ratio=None)
    ordered = ordered_cases([item, unknown, higher])
    assert ordered[0] is higher
    assert full_development(higher, higher) and full_development(unknown, higher)
    assert not full_development(item, higher)
    precision = precision_table(item)["rows"][0]
    assert precision["demand"] == "0.2" and precision["capacity"] == "1"
    assert item["source"]["Fibers"]["checks"][0]["demand"] == .002


def test_condensed_word_retains_governing_chain_without_repeated_formula_blocks(sample):
    from axis.reportes.column_standalone_docx import add_worked_case
    from axis.reportes.native_tables import setup_document

    item = build_compact_report(sample)["autonomous"]["cases"][0]
    full, compact = Document(), Document()
    for doc in (full, compact):
        setup_document(doc)
    add_worked_case(full, item)
    add_worked_case(compact, item, full=False)
    assert len(compact.element.xpath(".//m:oMath")) < len(full.element.xpath(".//m:oMath"))
    text = "\n".join([*(p.text for p in compact.paragraphs), *(c.text for t in compact.tables for r in t.rows for c in r.cells)])
    assert all(label in text for label in ("Contribuciones de carga sostenida", "EI", "Pc", "δ adoptado", "Hipótesis gobernante"))
    assert all(label in text for label in ("0.027", "0.024", "Pu [kgf]", "Pu [tf]", "Error estimado [%]"))
