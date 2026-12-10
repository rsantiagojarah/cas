"""Procedimiento real del CLI con entrada redirigida y COM bloqueado, solo en carpetas temporales."""

import json
import os
from pathlib import Path
import subprocess
import sys

from axis.cli.wall_prompts import SetupPrompt
from axis.cli.wall_setup import read_catalog


ROOT = Path(__file__).resolve().parents[1]
ENTRY = """
import sys
sys.modules.update({name: None for name in ('comtypes', 'pythoncom', 'win32com')})
from axis.cli.cli import main
raise SystemExit(main())
"""


def execute(arguments, answers, workspace):
    result = subprocess.run(
        [sys.executable, "-B", "-c", ENTRY, "muros", *arguments],
        input="\n".join(answers) + "\n", cwd=workspace, text=True, encoding="utf-8",
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30,
        env=dict(os.environ, PYTHONPATH=str(ROOT), PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1"),
    )
    assert result.returncode == 0, result.stdout
    return result.stdout


def test_terminal_can_create_and_edit_a_project_without_writing_json_or_accessing_models(tmp_path):
    path = tmp_path / "muros.json"
    answers = ["", "2", "M1", "Nivel 1,Nivel 2", "300", "0", "", "250", "G,SX,SY", "ninguno",
               "210", "4200", "", "detalles.dxf", "cm", "S1", "", "", "", "n", "", "120", "25", "16",
               "todos", "7", "3", "1", "", "", "n", "n", "0"]
    output = execute(["iniciar", str(path), "--asistente"], answers, tmp_path)
    assert "Configuración guardada" in output
    config = json.loads(path.read_text(encoding="utf-8"))
    wall = config["walls"][0]
    assert wall["pier"] == "M1" and wall["stories"][1]["elevation_cm"] == 550
    assert wall["checks"]["R_by_combination"] == {"SX": 7, "SY": 3}
    assert wall["axes"]["confirmed"] is False
    original = path.read_bytes()
    output = execute(["editar", str(path), "--asistente"], ["7", "Edificio revisado", "results/nuevo", "0"], tmp_path)
    assert "Respaldo anterior" in output
    edited = json.loads(path.read_text(encoding="utf-8"))
    assert edited == dict(config, title="Edificio revisado", output="results/nuevo")
    assert next(tmp_path.glob("*.bak-*")).read_bytes() == original
    assert not list(tmp_path.glob("*.dxf"))


def test_failed_etabs_read_offers_explicit_manual_entry_instead_of_fabricating_a_catalog():
    answers = iter(["1", "2", "P1", "Story1", "280", "0", ""])
    messages, calls = [], []

    def unavailable():
        calls.append(True)
        raise ValueError("ETABS cerrado")

    catalog = read_catalog(SetupPrompt(lambda _: next(answers), messages.append), unavailable)
    assert len(calls) == 1
    assert any("ETABS cerrado" in message for message in messages)
    assert catalog["stories"] == {"Story1": {"height_cm": 280, "elevation_cm": 280}}
    assert catalog["combinations"] == []
