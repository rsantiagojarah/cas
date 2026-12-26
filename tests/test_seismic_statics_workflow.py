"""Comando público, persistencia del mínimo y flujo completo sobre una sesión simulada."""

from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import pytest

from axis.application.seismic_statics import build_plan, generate_statics
from axis.cli.sismo_estaticos import handle_sismo_estaticos
from axis.core.exceptions import InvalidInput
from axis.data.seismic_analysis import analyze_seismic
from axis.data.seismic_capture import capture_seismic
from axis.sismico.sismo_persistencia_2026 import guardar_analisis_sismo, listar_analisis_sismo
from seismic_fakes import FakeSap, records_for


@pytest.fixture
def workflow(tmp_path):
    sap = FakeSap(tmp_path)
    snapshot, _ = capture_seismic(sap=sap, reader=sap.reader)
    for record in records_for(snapshot):
        guardar_analisis_sismo(tmp_path, record["parametros"], [], "Prueba sin modelo real")
    return tmp_path, sap, snapshot


def test_preview_persists_full_trace_and_does_not_write_or_run_etabs(workflow):
    project, sap, snapshot = workflow
    result = generate_statics(project, capture=lambda: (snapshot, sap))
    assert result["status"] == "PROPUESTO" and sap.events == []
    folder = Path(result["folder"])
    assert (folder / "plan.json").exists() and (folder / "resumen.md").exists()
    assert not (folder.parent / "propiedad.json").exists()
    assert result["plan"]["directions"]["X"]["target_base_tf"] == 120


def test_full_workflow_uses_one_capture_then_explicit_apply_and_analysis(workflow, monkeypatch):
    project, sap, snapshot = workflow
    import axis.application.seismic_statics as application

    monkeypatch.setattr(application, "analyze_seismic", lambda sap, plan: analyze_seismic(sap, plan, reader=sap.reader))
    result = generate_statics(project, capture=lambda: (snapshot, sap), apply=True, analyze=True, accept_pending=True)
    assert result["status"] == "ANALIZADO_Y_CONTRASTADO"
    assert (Path(result["folder"]).parent / "propiedad.json").exists()
    assert "run" in sap.events and sap.locked
    assert not (project / ".sismo-estaticos.lock").exists()


@pytest.mark.parametrize("problem", ["missing", "legacy", "other_model", "minimum", "different_site"])
def test_absent_or_stale_analysis_is_not_used_for_a_new_model(workflow, problem):
    _, sap, snapshot = workflow
    records = deepcopy(records_for(snapshot))
    if problem == "missing":
        records.pop()
    elif problem == "legacy":
        records[0]["parametros"].pop("modelo_etabs")
    elif problem == "other_model":
        records[0]["parametros"]["modelo_etabs"] = {"path": "otro.edb"}
    elif problem == "minimum":
        records[0]["parametros"].pop("cortante_minimo")
    elif problem == "different_site":
        records[0]["parametros"]["zona"] = 3
    with pytest.raises(ValueError):
        build_plan(snapshot, records)
    assert sap.events == []


def test_cli_help_is_available_without_loading_the_application(tmp_path):
    assert "--aceptar-tablas-pendientes" in handle_sismo_estaticos(["help"], tmp_path)
    for arguments in (["generar", "--analizar"], ["generar", "--aplicar"], ["generar", "--inexistente"]):
        with pytest.raises(InvalidInput):
            handle_sismo_estaticos(arguments, tmp_path)


def test_root_command_dispatch_preserves_old_help_and_routes_new_command(tmp_path):
    from axis.cli.sismo_handlers_2026 import handle_sismo_2026

    with patch("axis.cli.sismo_handlers_2026._get_project_path", return_value=tmp_path):
        assert "diferencias" in handle_sismo_2026(["estaticos", "help"])
    assert "estaticos generar" in handle_sismo_2026([])
    assert "cas sismo 2026 list" in handle_sismo_2026([])


def test_standard_analysis_persists_model_and_numeric_minimum_without_dataframe(tmp_path):
    from axis.cli.sismo_handlers_2026 import handle_sismo_calcular
    from test_sismo_crud_2026 import _resultado_minimo

    result = _resultado_minimo()
    result["model_context"] = {"path": str(tmp_path / "modelo.edb")}
    result["datos_cort"] = dict(estado="verificado", cortante_minima_requerida=120, tabla=None)
    with patch("axis.cli.sismo_handlers_2026._get_project_path", return_value=tmp_path), \
            patch("axis.cli.sismo_handlers_2026.ejecutar_analisis_sismico", return_value=result), \
            patch("axis.cli.sismo_handlers_2026._construir_salida_pasos", return_value=(["Prueba"], [])):
        handle_sismo_calcular(["X", "4", "C", "S2", "6", "1", "1", "concreto"])
    parameters = listar_analisis_sismo(tmp_path)[0]["parametros"]
    assert parameters["modelo_etabs"] == result["model_context"]
    assert parameters["cortante_minimo"] == dict(estado="verificado", cortante_minima_requerida=120)
