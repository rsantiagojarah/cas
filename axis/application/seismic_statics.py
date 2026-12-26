"""Generación, revisión y aplicación explícita de patrones estáticos derivados del espectro."""

from pathlib import Path

from axis.data.seismic_analysis import analyze_seismic
from axis.data.seismic_apply import apply_seismic
from axis.data.seismic_capture import capture_seismic
from axis.data.seismic_store import generation_lock, load_json, output_folder, save_json
from axis.reportes.seismic_statics import render_plan
from axis.sismico.estaticos_calculos import METHOD, floor_forces, load_patterns
from axis.sismico.estaticos_combinaciones import signed_combinations
from axis.sismico.sismo_persistencia_2026 import listar_analisis_sismo


def select_analysis(records, direction, model, identifier=None):
    matches = [record for record in records if record.get("parametros", {}).get("sentido", "").upper() == direction
               and (identifier is None or record["id"] == identifier)]
    if not matches:
        raise ValueError(f"Falta el análisis sísmico 2026 de {direction}; ejecútelo antes de generar estáticos.")
    record = max(matches, key=lambda item: item["timestamp"])
    parameters = record["parametros"]
    if parameters.get("modelo_etabs") != model:
        raise ValueError(f"El análisis {direction} no acredita este modelo. Repita cas sismo 2026 {direction} con sus parámetros.")
    check = parameters.get("cortante_minimo", {})
    if check.get("estado") != "verificado" or check.get("cortante_minima_requerida") is None:
        raise ValueError(f"El análisis {direction} no contiene una verificación numérica del cortante mínimo.")
    return dict(id=record["id"], timestamp=record["timestamp"], parameters=parameters)


def build_plan(snapshot, records, *, analysis_x=None, analysis_y=None, eccentricity=0.05, orthogonal=0.30):
    analyses, directions = {}, {}
    for axis, identifier in (("X", analysis_x), ("Y", analysis_y)):
        analyses[axis] = select_analysis(records, axis, snapshot["model"], identifier)
        parameters = analyses[axis]["parameters"]
        directions[axis] = floor_forces(snapshot["stories"], snapshot["shears"][axis], snapshot["static_base"][axis],
                                        direction=axis, ia=parameters["ia"], ip=parameters["ip"])
    for name in ("zona", "categoria", "perfil"):
        if analyses["X"]["parameters"].get(name) != analyses["Y"]["parameters"].get(name):
            raise ValueError(f"Los análisis X e Y tienen distinto parámetro {name}.")
    patterns = load_patterns(directions, snapshot["diaphragms"], eccentricity=eccentricity)
    references = snapshot.get("combination_spectra", snapshot["spectra"])
    combinations = signed_combinations(snapshot["combinations"], references, patterns, orthogonal=orthogonal)
    return dict(schema_version=1, method=METHOD, status="PROPUESTO", snapshot=snapshot, analyses=analyses,
                directions=directions, patterns=patterns, combinations=combinations, orthogonal=orthogonal,
                interpretation="Patrón estático adoptado; no recupera estados simultáneos ni equivalencia de esfuerzos espectrales.")


def generate_statics(project, *, apply=False, analyze=False, accept_pending=False, capture=None,
                     spectrum_x="SPX", spectrum_y="SPY", **options):
    project = Path(project)
    if analyze and not apply:
        raise ValueError("--analizar requiere --aplicar.")
    if apply and not accept_pending:
        raise ValueError("--aplicar requiere --aceptar-tablas-pendientes: CSI importa toda la cola tabular pendiente.")
    if capture is None:
        def capture():
            return capture_seismic(spectra={"X": spectrum_x, "Y": spectrum_y}, combination_spectra={"X": "SPX", "Y": "SPY"})
    ownership_path = project / "results" / "sismo_estaticos_2026" / "propiedad.json"
    with generation_lock(project):
        snapshot, sap = capture()
        plan = build_plan(snapshot, listar_analisis_sismo(project), **options)
        folder = output_folder(project)
        save_json(folder / "plan.json", plan)
        result = dict(status="PROPUESTO", folder=str(folder), plan=plan)
        try:
            if apply:
                application, ownership = apply_seismic(sap, plan, folder, load_json(ownership_path), accept_pending=accept_pending)
                save_json(ownership_path, ownership)
                result.update(status=application["status"], application=application)
                if analyze:
                    analysis = analyze_seismic(sap, plan)
                    result.update(status=analysis["status"], analysis=analysis)
        except Exception as exc:
            result.update(status="ERROR", error=str(exc))
            save_json(folder / "resultado.json", result)
            raise
        save_json(folder / "resultado.json", result)
        (folder / "resumen.md").write_text(render_plan(result), encoding="utf-8")
        return result
