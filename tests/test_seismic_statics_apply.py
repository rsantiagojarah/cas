"""Escritura simulada: respaldo previo, propiedad, conservación e importación parcial."""

from pathlib import Path
import pytest

from axis.application.seismic_statics import build_plan
from axis.data.seismic_analysis import analyze_seismic
from axis.data.seismic_apply import apply_seismic
from axis.data.seismic_capture import capture_seismic
from axis.data.seismic_store import load_json
from axis.data.seismic_tables import PATTERNS, USER_LOADS
from seismic_fakes import FakeSap, records_for


@pytest.fixture
def sample(tmp_path):
    sap = FakeSap(tmp_path)
    snapshot, _ = capture_seismic(sap=sap, reader=sap.reader)
    plan = build_plan(snapshot, records_for(snapshot))
    folder = tmp_path / "salida"
    folder.mkdir()
    return sap, plan, folder


def test_explicit_table_queue_acceptance_is_required_before_mutating(sample):
    sap, plan, folder = sample
    with pytest.raises(ValueError, match="aceptar-tablas"):
        apply_seismic(sap, plan, folder)
    assert sap.events == []


def test_apply_backs_up_first_preserves_foreign_definitions_and_checks_roundtrip(sample):
    sap, plan, folder = sample
    original_patterns = [dict(row) for row in sap.DatabaseTables.rows[PATTERNS]]
    original_combos = {name: list(members) for name, members in sap.combinations.items()}
    result, ownership = apply_seismic(sap, plan, folder, accept_pending=True)
    assert result["status"] == "APLICADO_SIN_ANALIZAR"
    assert Path(result["backup"]).read_bytes() == sap.path.read_bytes()
    assert sap.events[0:2] == ["save", "lock:False"]
    assert "run" not in sap.events and not sap.locked
    assert all(row in sap.DatabaseTables.rows[PATTERNS] for row in original_patterns)
    assert all(sap.combinations[name] == members for name, members in original_combos.items())
    assert len(ownership["patterns"]) == 6
    from axis.data.seismic_tables import owned_rows, read_tables

    rows = owned_rows(read_tables(sap)[1], set(plan["patterns"]))
    assert all(row["LoadAtCM"] == "Yes" and float(row["EccRatio"]) == 0 for row in rows)


def test_idempotent_application_does_not_duplicate_or_unlock_again(sample):
    sap, plan, folder = sample
    _, ownership = apply_seismic(sap, plan, folder, accept_pending=True)
    sap.locked = True
    before = list(sap.events)
    result, _ = apply_seismic(sap, plan, folder, ownership, accept_pending=True)
    assert result["status"] == "SIN_CAMBIOS" and sap.events == before


def test_manually_changed_owned_loads_are_not_overwritten(sample):
    sap, plan, folder = sample
    _, ownership = apply_seismic(sap, plan, folder, accept_pending=True)
    sap.locked = True
    sap.DatabaseTables.rows[USER_LOADS][0]["Fx"] = "999"
    before = list(sap.events)
    with pytest.raises(ValueError, match="modificadas fuera"):
        apply_seismic(sap, plan, folder, ownership, accept_pending=True)
    assert sap.events == before


def test_foreign_name_collision_is_rejected_without_unlocking(sample):
    sap, plan, folder = sample
    sap.DatabaseTables.rows[PATTERNS].append(dict(Name="CAS_ES_X_E0", Type="Quake", SelfWtMult="0", AutoLoad=""))
    with pytest.raises(ValueError, match="ajenas"):
        apply_seismic(sap, plan, folder, accept_pending=True)
    assert sap.events == []


def test_unknown_importable_field_fails_before_any_model_change(sample):
    sap, plan, folder = sample
    sap.DatabaseTables.fields[USER_LOADS].append("NuevaReglaCSI")
    with pytest.raises(ValueError, match="no compatible"):
        apply_seismic(sap, plan, folder, accept_pending=True)
    assert sap.events == []


def test_filtered_definition_table_cannot_delete_foreign_patterns(sample):
    sap, plan, folder = sample
    original = sap.LoadPatterns.GetNameList
    sap.LoadPatterns.GetNameList = lambda: [3, [*original()[1], "patrón oculto"], 0]
    with pytest.raises(ValueError, match="filtrada o incompleta"):
        apply_seismic(sap, plan, folder, accept_pending=True)
    assert sap.events == []


def test_filtered_user_load_table_cannot_delete_foreign_loads(sample):
    sap, plan, folder = sample
    sap.DatabaseTables.rows[PATTERNS].append(dict(Name="Usuario", Type="Quake", SelfWtMult="0", AutoLoad="User Loads"))
    with pytest.raises(ValueError, match="User Loads está incompleta"):
        apply_seismic(sap, plan, folder, accept_pending=True)
    assert sap.events == []


def test_known_metadata_fields_keep_native_pattern_type_and_guid(sample):
    sap, plan, folder = sample
    table = sap.DatabaseTables
    for row in table.rows[PATTERNS]:
        row.update(Type="Seismic", IsAuto="No", GUID="original-" + row["Name"])
    result, _ = apply_seismic(sap, plan, folder, accept_pending=True)
    assert result["status"] == "APLICADO_SIN_ANALIZAR"
    assert all(row["Type"] == "Seismic" for row in table.rows[PATTERNS])
    assert sap.pattern_row("SISMOX")["GUID"] == "original-SISMOX"
    assert sap.pattern_row("CAS_ES_X_E0")["GUID"]


def test_csi_continuation_rows_inherit_only_pattern_metadata(sample):
    from axis.data.seismic_tables import read_tables, verify_loads

    sap, plan, folder = sample
    apply_seismic(sap, plan, folder, accept_pending=True)
    for index, row in enumerate(sap.DatabaseTables.rows[USER_LOADS]):
        if index % 4:
            for field in ("Name", "LoadAtCM", "EccRatio", "NumberSets", "SetNumber"):
                row[field] = ""
    verify_loads(read_tables(sap), plan, sap.unit)


def test_partial_import_does_not_claim_success_or_cancel_foreign_edits(sample):
    sap, plan, folder = sample
    sap.DatabaseTables.warning = 1
    with pytest.raises(ValueError, match="parciales"):
        apply_seismic(sap, plan, folder, accept_pending=True)
    audit = load_json(folder / "aplicacion.json")
    assert audit["status"] == "ERROR_APLICACION" and audit["partial_changes_possible"]
    assert Path(audit["backup"]).is_file()
    assert "run" not in sap.events


def test_explicit_analysis_contrasts_story_shears_and_restores_flags(sample):
    sap, plan, folder = sample
    apply_seismic(sap, plan, folder, accept_pending=True)
    flags = dict(sap.flags)
    result = analyze_seismic(sap, plan, reader=sap.reader)
    assert result["status"] == "ANALIZADO_Y_CONTRASTADO"
    assert result["maximum_shear_error_tf"] < 1e-10
    assert sap.flags == flags and "run" in sap.events and sap.locked


def test_bad_result_is_not_a_verified_analysis(sample):
    sap, plan, folder = sample
    apply_seismic(sap, plan, folder, accept_pending=True)
    sap.DatabaseTables.rows[USER_LOADS][0]["Fx"] = "999"
    with pytest.raises(ValueError, match="no reproduce"):
        analyze_seismic(sap, plan, reader=sap.reader)
