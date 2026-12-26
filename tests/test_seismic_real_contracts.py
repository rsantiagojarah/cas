"""Contratos observados en ETABS 19; todos los datos y sesiones de estas pruebas son simulados."""

import pytest

from axis.application.seismic_statics import build_plan, generate_statics
from axis.data.seismic_apply import apply_seismic
from axis.data.seismic_capture import capture_seismic
from axis.data.seismic_store import load_json
from axis.data.seismic_tables import PATTERNS, USER_LOADS
from axis.sismico.sismo_persistencia_2026 import guardar_analisis_sismo
from seismic_fakes import FakeSap, records_for


@pytest.fixture
def session(tmp_path):
    sap = FakeSap(tmp_path)
    snapshot, _ = capture_seismic(sap=sap, reader=sap.reader)
    return sap, snapshot


def test_autoload_is_derived_readonly_and_actual_set_keys_are_written(session, tmp_path):
    sap, snapshot = session
    plan = build_plan(snapshot, records_for(snapshot))
    apply_seismic(sap, plan, tmp_path, accept_pending=True)
    proposals = load_json(tmp_path / "importacion_propuesta.json")
    loads = next(table for table in proposals if table["key"] == USER_LOADS)
    assert all(table["key"] != PATTERNS for table in proposals)
    assert {"Number Load Sets", "Load Set Number", "Eccentricity Ratio", "Diaphragm"}.issubset(loads["fields"])
    assert sum(row["Number Load Sets"] == "1" for row in loads["rows"]) == 6
    assert sap.pattern_row("CAS_ES_X_E0")["AutoLoad"] == "User Loads"


def test_auto_generated_patterns_are_not_imported_or_deleted(session, tmp_path):
    sap, snapshot = session
    sap.DatabaseTables.rows[PATTERNS].append(dict(Name="~LLRF", IsAuto="Yes", Type="Other", SelfWtMult="0", AutoLoad="", GUID="auto"))
    plan = build_plan(snapshot, records_for(snapshot))
    apply_seismic(sap, plan, tmp_path, accept_pending=True)
    imports = load_json(tmp_path / "importacion_propuesta.json")
    assert all(table["key"] != PATTERNS for table in imports)
    assert sap.pattern_row("~LLRF")["IsAuto"] == "Yes"


def test_alternative_pure_cases_do_not_lose_original_combination_references(session):
    _, snapshot = session
    snapshot["spectra"] = {"X": "CAS_RS_X", "Y": "CAS_RS_Y"}
    snapshot["combination_spectra"] = {"X": "SPX", "Y": "SPY"}
    plan = build_plan(snapshot, records_for(snapshot))
    assert plan["combinations"]
    assert {item["source"] for item in plan["combinations"].values()} == {"U_X", "U_Y"}


def test_public_workflow_passes_explicit_pure_case_names(session, tmp_path, monkeypatch):
    import axis.application.seismic_statics as application

    sap, snapshot = session
    requested = []
    for record in records_for(snapshot):
        guardar_analisis_sismo(tmp_path, record["parametros"], [], "Prueba")

    def capture(**kwargs):
        requested.append(kwargs)
        return snapshot, sap

    monkeypatch.setattr(application, "capture_seismic", capture)
    result = generate_statics(tmp_path, spectrum_x="CAS_RS_X", spectrum_y="CAS_RS_Y")
    assert result["status"] == "PROPUESTO"
    assert requested == [dict(spectra={"X": "CAS_RS_X", "Y": "CAS_RS_Y"}, combination_spectra={"X": "SPX", "Y": "SPY"})]


def test_sismo_source_selects_physical_base_instead_of_story1(session, monkeypatch):
    from axis.data import etabs_source
    from axis.sismico import etapa3_analisis

    sap, _ = session
    monkeypatch.setattr(etabs_source, "conectar_con_etabs", lambda **kwargs: (sap, None, None))
    frame, _ = sap.reader(sap, "Story Forces", [], cases=["SPX", "SPY", "SISMOX", "SISMOY"])
    monkeypatch.setattr(etapa3_analisis, "get_table", lambda *args, **kwargs: frame)
    result = etabs_source.EtabsSource().get_cortante_minima(log=False)
    assert result["x"]["piso_basal"] == "Piso bajo"
    assert result["x"]["cortante_minima_requerida"] == 120
    assert result["y"]["cortante_minima_requerida"] == 80
    assert sap.events == []
