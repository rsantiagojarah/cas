"""La aceleración conserva cobertura, errores, procedencia y presentación públicas."""
from copy import deepcopy
from types import SimpleNamespace
import pytest
from axis.columnas import verification
from axis.cli import columnas_execution
from axis.sections.query_cache import prefetch_capacities


def test_max_min_reuses_identical_queries_without_merging_source_rows(monkeypatch):
    points = [dict(angle=a, p=p, m2=m2*f, m3=m3*f)
              for a, m2, m3 in ((0, 0, 10), (90, 2, 0), (180, 0, -3), (270, -4, 0))
              for p, f in ((-100, 0), (0, 1), (100, 0))]
    assignment = dict(Unique_Name="C1", Diagrama_Nominal="S", Diagrama_Ultimo="S",
                      EjesConfirmados=True, Giro=0, Origen2=0, Origen3=0)
    common = dict(Story="S1", Unique_Name="C1", Station=0, Output_Case="U")
    rows = [dict(common, Step_Type="Max", P=0, M2=1, M3=8), dict(common, Step_Type="Min", P=-10, M2=-3, M3=-2)]
    calls = []

    def checked(bundle, p, m2, m3, *args):
        calls.append((p, m2, m3))
        return dict(c_nominal_cm=10)

    monkeypatch.setattr("axis.columnas.fiber_capacity.verify_fiber_point", checked)
    bundle = dict(engine=SimpleNamespace(native=None), capacity_cache={})
    result = verification.compute_pm_verification(rows, [assignment], {}, {"S": points}, fiber_sections={"S": bundle})
    assert len(calls) == len(set(calls)) == 8
    assert len(result) == 2 and all(len(row["Design_Cases"]) == 8 for row in result)
    assert [row["Raw_M2"] for row in result] == [1, -3]
    assert [row["Step_Type"] for row in result] == ["Max", "Min"]
    result[0]["Design_Cases"][0]["Fibers"]["c_nominal_cm"] = 999
    assert result[1]["Design_Cases"][0]["Fibers"]["c_nominal_cm"] == 10


def test_batch_errors_remain_individual_and_do_not_poison_good_queries():
    class Native:
        def capacity_results(self, requests, samples):
            return [(None, "Sin solución") if request[0] == -10 else ((2, 0, 3, 0.7), None) for request in requests]

    cache = {}
    prefetch_capacities(SimpleNamespace(native=Native()), cache, [(-10, 0, 1), (-5, 0, 1)])
    assert (-10, 0, False) not in cache
    assert cache[(-5, 0, False)]["moment_tf_m"] == 3
    assert cache[(-5, 0, True)]["phi"] == 0.7


def test_progress_flag_does_not_make_design_partial_or_change_rendered_results(tmp_path, monkeypatch, capsys):
    calls = []

    def design(project, **options):
        calls.append(options)
        if options.get("progress"):
            options["progress"](dict(stage="verificacion_pm", phase="progress", completed=25, total=50))
        return {"same": "result"}

    monkeypatch.setattr(columnas_execution, "run_column_design", design)
    monkeypatch.setattr(columnas_execution, "render_design", lambda data: str(data))
    plain = columnas_execution.execute_stage(tmp_path, [])
    with_progress = columnas_execution.execute_stage(tmp_path, ["--progreso"])
    assert plain == with_progress
    assert calls[0]["scope"] == calls[1]["scope"] == "all"
    assert "25/50" in capsys.readouterr().err
