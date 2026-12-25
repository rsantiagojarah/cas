"""Flujo completo con exportaciones ETABS simuladas y un proyecto temporal."""

import copy
import json
from pathlib import Path
import pandas as pd
import pytest
from axis.cli import handlers_muros as cli
from axis.cli.muros_import import DESIGN_COMBINATIONS, normalize_pier_forces
from axis.core.database import write_csv, write_json, read_json
import axis.operations.muros_diseno  # registra las operaciones reales
from axis.core.contracts import WallSources
from axis.cli import muros_etabs


def diagram():
    return [
        dict(angle=a, p=p, m2=m2 * scale, m3=m3 * scale)
        for a, m2, m3 in ((0, 0, 1000), (90, 100, 0), (180, 0, -500), (270, -50, 0))
        for p, scale in ((-1000, 0), (0, 1), (300, 0))
    ]


@pytest.fixture
def model(tmp_path, monkeypatch):
    frame = pd.DataFrame(
        [
            dict(
                Story="Azotea",
                Pier="TEST",
                **{
                    "Output Case": combo,
                    "Location": end,
                    "P": -10,
                    "V2": -5,
                    "V3": 1,
                    "T": -0.1,
                    "M2": -0.2,
                    "M3": 50 if end == "Bottom" else -40,
                },
            )
            for combo in DESIGN_COMBINATIONS
            for end in ("Top", "Bottom")
        ]
    )
    sources = WallSources(
        lambda: tmp_path,
        lambda pier: (normalize_pier_forces(frame, pier).to_dict("records"), pier),
        lambda: ({"Azotea": 3}, {"Azotea": 3}),
        lambda *args: {1: (10, 10000)},
        lambda: None,
    )
    monkeypatch.setattr(muros_etabs, "services", lambda: sources)
    fields = ["muro", "Diagrama_Nominal", "Diagrama_Ultimo", "EjesConfirmados", "Giro", "Origen2", "Origen3"]
    write_csv(tmp_path, [dict(zip(fields, ["TEST", "SEC", "SEC", True, 0, 0, 0]))], "muro_asignaciones", fields)
    write_json(tmp_path, "diagramas.json", {"SEC_nominal": diagram(), "SEC_ultimo": diagram()})
    return tmp_path, frame


def test_original_forces_and_checked_status_are_persisted_before_reporting(model):
    project, frame = model
    original = frame.copy(deep=True)
    report = cli.handle_muro_etabs_diseno(["TEST", "400", "20", "210", "4200", "4200", "TEST"])
    result = read_json(project, "muros_verificaciones.json")["TEST"]
    assert result["diseno_ok"] is True
    assert "TEST   ->   CUMPLE" in report
    assert len(result["pm_resultados"]) == 10
    saved = pd.read_csv(project / "results/muros_multi/TEST_etabs.csv")
    assert list(saved["P"]) == list(frame["P"])
    assert list(saved["M2"]) == list(frame["M2"])
    assert list(saved["M3"]) == list(frame["M3"])
    assert set(saved["Location"]) == {"Top", "Bottom"}
    assert frame.equals(original)
    assert (project / "results/muro_multi_TEST_pm.png").stat().st_size > 1000
    csv = pd.read_csv(project / "results/muros_multi/TEST_P1.csv")
    assert bool(csv.iloc[0]["diseno_ok"]) is True
    assert "TEST   ->   CUMPLE" in cli.handle_muro_multi_report(["TEST"])


@pytest.mark.parametrize("failure", ["geometry", "moment"])
def test_passing_pm_cannot_hide_other_failures_and_outside_points_stay_visible(model, failure):
    project, frame = model
    thickness = "10" if failure == "geometry" else "20"
    if failure == "moment":
        frame.loc[0, "M3"] = -2000
    report = cli.handle_muro_etabs_diseno(["TEST", "400", thickness, "210", "4200", "4200", "TEST"])
    result = read_json(project, "muros_verificaciones.json")["TEST"]
    assert result["diseno_ok"] is False
    assert "TEST   ->   NO CUMPLE" in report
    csv = pd.read_csv(project / "results/muros_multi/TEST_P1.csv")
    assert bool(csv.iloc[0]["diseno_ok"]) is False


def test_unconfirmed_axes_never_approve(model):
    project, _ = model
    fields = ["muro", "Diagrama_Nominal", "Diagrama_Ultimo"]
    write_csv(project, [dict(zip(fields, ["TEST", "SEC", "SEC"]))], "muro_asignaciones", fields)
    output = cli.handle_muro_etabs_diseno(["TEST", "400", "20", "210", "4200", "4200", "TEST"])
    result = read_json(project, "muros_verificaciones.json")["TEST"]
    assert result["diseno_ok"] is False
    assert "Falta confirmar ejes" in output
