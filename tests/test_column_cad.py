"""Superficies reales por fibras desde un DXF sintético; sin ETABS ni AutoCAD conectados."""
from copy import deepcopy
import json
from pathlib import Path
import ezdxf
import pytest

from axis.application.column_fibers import refresh_surfaces
from axis.application.column_design import run_column_design
from axis.application.plate_sections import build_sections as wall_builder
from axis.application.section_surfaces import build_sections
from axis.application.section_setup import new_cad_section
from axis.data.column_project import encode_csv, encode_json, publish
from axis.core.database import read_json, read_csv
from axis.columnas.axes import vertical_frame


def drawing(path, width=30, diameter=1.6, missing_first=False):
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.CM
    model = doc.modelspace()
    for name, offset in (("C1", 0), ("C2", 100)):
        layers = new_cad_section(name, {}, path.name, "cm")["cad"]["layers"]
        for layer in layers.values():
            doc.layers.add(layer)
        w = width if name == "C1" else 30
        model.add_lwpolyline([(offset, 0), (offset+w, 0), (offset+w, 40), (offset, 40)], close=True,
                            dxfattribs={"layer": layers["concrete"]})
        if name == "C1" and missing_first:
            continue
        for index, (x, y) in enumerate(((4, 4), (15, 4), (26, 4), (4, 20), (26, 20), (4, 36), (15, 36), (26, 36))):
            d = diameter if name == "C1" and index == 0 else 1.6 if name == "C1" else 1.2
            model.add_circle((offset+x, y), d/2, dxfattribs={"layer": layers["bars"]})
    doc.saveas(path)


@pytest.fixture(scope="module")
def cad(tmp_path_factory):
    folder = tmp_path_factory.mktemp("column-cad")
    path = folder / "detalles.dxf"
    drawing(path)
    config = {"version": 1, "diagram_prefix": "COL_",
              "analysis": {"fiber_size_cm": 15, "angles": 12, "stations": 15, "surface_tolerance": 0.05},
              "sections": {name: new_cad_section(name, dict(fc=210, fy=4200, es=2000000), path.name, "cm") for name in ("C1", "C2")},
              "columns": [{"unique_name": str(i), "story": "S1", "section": name,
                           "axes": dict(confirmed=True, rotation_deg=0, d2_m=0, d3_m=0, revision="initial")}
                          for i, name in enumerate(("C1", "C2"), 1)]}
    config_path = folder / "columnas.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    return path, config_path, config


def prepare(project):
    forces = [dict(Story="S1", Unique_Name=un, Station=station, Output_Case="G", Step_Type="", P=-10, M2=0.2, M3=1)
              for un in ("1", "2") for station in (0, 3)]
    props = [dict(Story="S1", Unique_Name=un, k=1, lu=300, Ix=160000, Iy=90000, Ag=1200,
                  Ec=15000*210**0.5, Bd=0.5, fc=210, fy=4200) for un in ("1", "2")]
    tables = {"col_esfuerzos": forces, "col_props": props, "col_factor_r": [dict(R_X=7, R_Y=3)],
              "col_story_forces": [dict(Story="S1", Output_Case="SX", P=100, VX=50, VY=0),
                                   dict(Story="S1", Output_Case="SY", P=100, VX=0, VY=50)],
              "col_drifts": [dict(Story="S1", Output_Case=case, Drift=0.001) for case in ("SPX", "SPY")],
              "col_alturas": [dict(Story="S1", Height=3)]}
    files = {f"elements/{name}.csv": encode_csv(rows) for name, rows in tables.items()}
    files["elements/col_ejes.json"] = encode_json({un: vertical_frame(0) for un in ("1", "2")})
    publish(project, files)


def test_wall_and_column_surface_builders_are_the_same_implementation():
    assert wall_builder is build_sections


def test_one_cad_keeps_types_separate_and_generates_signed_nominal_and_design_surfaces(cad, tmp_path):
    path, config_path, _ = cad
    before = path.read_bytes()
    bundles = refresh_surfaces(tmp_path / "project", config_path)
    assert path.read_bytes() == before
    assert all("error" not in bundle for bundle in bundles.values()), bundles
    first, second = bundles["COL_C1"], bundles["COL_C2"]
    assert first["properties"]["area_cm2"] == second["properties"]["area_cm2"] == pytest.approx(1200)
    assert first["properties"]["steel_cm2"] > second["properties"]["steel_cm2"]
    assert first["properties"]["inertia_cm4"][0, 0] == pytest.approx(90000)
    assert first["properties"]["inertia_cm4"][1, 1] == pytest.approx(160000)
    assert all(any(point[axis] < 0 for point in first[kind]) and any(point[axis] > 0 for point in first[kind])
               for kind in ("nominal", "ultimate") for axis in ("m2", "m3"))
    assert all(first["surface_accuracy"][kind]["converged"] for kind in ("nominal", "ultimate"))
    from axis.sections.surface import moment_capacity

    about_two = moment_capacity(first["engine"], -10, 1, 0)["moment_tf_m"]
    about_three = moment_capacity(first["engine"], -10, 0, 1)["moment_tf_m"]
    assert about_two > about_three  # 40 cm en +3 resiste más momento alrededor de +2.


def test_existing_column_design_uses_cad_surfaces_and_direct_fiber_precision(cad, tmp_path):
    _, path, _ = cad
    project = tmp_path / "project"
    prepare(project)
    refresh_surfaces(project, path)
    result = run_column_design(project)
    assert result["state"] == "CUMPLE", result["tables"]["resumen_pm"]
    rows = result["tables"]["verificacion_pm"]
    assert len(rows) == 4
    assert all(row["Fibers"]["c_nominal_cm"] > 0 for row in rows)
    assert all(all(check["ok"] is True for check in row["Fibers"]["checks"]) for row in rows)
    assert result["inputs"]["fibers"]["convention"].startswith("CAD X=+2")
    assert all(float(row["Raw_P"]) == -10 and row["Plot_P"] == -10 for row in rows)


def test_changing_bars_regenerates_capacity_but_does_not_invalidate_the_concrete_reference(cad, tmp_path):
    _, _, original = cad
    local = tmp_path / "changed.dxf"
    drawing(local)
    config = deepcopy(original)
    for section in config["sections"].values():
        section["cad"]["path"] = local.name
    path = tmp_path / "columns.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    project = tmp_path / "project"
    first = refresh_surfaces(project, path)
    drawing(local, diameter=2)
    second = refresh_surfaces(project)
    assert first["COL_C1"]["signature"] != second["COL_C1"]["signature"]
    assert first["COL_C2"]["signature"] == second["COL_C2"]["signature"]
    assert second["COL_C1"]["engine"].p0 > first["COL_C1"]["engine"].p0
    assert all(row["EjesConfirmados"] == "True" for row in read_csv(project, "col_asignaciones"))


def test_concrete_geometry_changes_require_reconfirmation_and_do_not_reconfirm_on_the_next_run(cad, tmp_path):
    _, _, original = cad
    local = tmp_path / "changed.dxf"
    drawing(local)
    config = deepcopy(original)
    for section in config["sections"].values():
        section["cad"]["path"] = local.name
    path = tmp_path / "columns.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    project = tmp_path / "project"
    refresh_surfaces(project, path)
    drawing(local, width=35)
    refresh_surfaces(project)
    refresh_surfaces(project)
    assert read_csv(project, "col_asignaciones")[0]["EjesConfirmados"] == "False"
    config["columns"][0]["axes"]["revision"] = "confirmed-new-geometry"
    path.write_text(json.dumps(config), encoding="utf-8")
    refresh_surfaces(project)
    assert read_csv(project, "col_asignaciones")[0]["EjesConfirmados"] == "True"


def test_a_bad_type_removes_old_capacities_and_preserves_other_types_and_external_diagrams(cad, tmp_path):
    _, _, original = cad
    local = tmp_path / "changed.dxf"
    drawing(local)
    config = deepcopy(original)
    for section in config["sections"].values():
        section["cad"]["path"] = local.name
    path = tmp_path / "columns.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    project = tmp_path / "project"
    refresh_surfaces(project, path)
    diagrams = read_json(project, "diagramas.json")
    diagrams["EXTERNAL_nominal"] = [{"unrelated": True}]
    publish(project, {"elements/diagramas.json": encode_json(diagrams)})
    drawing(local, missing_first=True)
    result = refresh_surfaces(project)
    stored = read_json(project, "diagramas.json")
    assert "error" in result["COL_C1"]
    assert "COL_C1_nominal" not in stored and "COL_C1_ultimo" not in stored
    assert "COL_C2_ultimo" in stored and stored["EXTERNAL_nominal"] == [{"unrelated": True}]


def test_existing_external_diagrams_are_not_overwritten(cad, tmp_path):
    _, path, _ = cad
    project = tmp_path / "project"
    publish(project, {"elements/diagramas.json": encode_json({"COL_C1_nominal": [1]})})
    with pytest.raises(ValueError, match="otra entrada"):
        refresh_surfaces(project, path)
    assert read_json(project, "diagramas.json") == {"COL_C1_nominal": [1]}


def test_bad_convergence_is_not_published_as_a_valid_surface(cad, tmp_path):
    _, path, _ = cad

    def builder(config, base, importer):
        return {name: {"surface_accuracy": {"nominal": {"converged": False}, "ultimate": {"converged": False}}}
                for name in config["sections"]}

    project = tmp_path / "project"
    result = refresh_surfaces(project, path, builder=builder)
    assert all("error" in bundle for bundle in result.values())
    assert read_json(project, "diagramas.json") == {}


def test_automatic_bd_feeds_the_real_cad_fiber_verification_without_changing_the_section(cad, tmp_path):
    _, path, _ = cad
    project = tmp_path / "project"
    prepare(project)
    refresh_surfaces(project, path)
    props = [dict(row, Bd=None, Bd_Mode="automatic") for row in read_csv(project, "col_props")]
    cases = [dict(row, Output_Case="D") for row in read_csv(project, "col_esfuerzos")]
    bd = {"mode": "automatic", "policy": {"live_fraction": 0},
          "combinations": {"G": {"type": 0, "members": [dict(kind=0, name="D", factor=1)]}},
          "cases": {"D": dict(type=1, fraction=1)}}
    publish(project, {"elements/col_props.csv": encode_csv(props), "elements/col_casos_bd.csv": encode_csv(cases),
                      "elements/col_bd.json": encode_json(bd)})
    result = run_column_design(project)
    assert result["state"] == "CUMPLE", result["tables"]["resumen_pm"]
    assert all(row["Bd"] == 1 for row in result["tables"]["bd"])
    assert all(row["Fibers"]["c_nominal_cm"] > 0 for row in result["tables"]["verificacion_pm"])
