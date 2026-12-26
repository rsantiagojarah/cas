"""Análisis solicitado explícitamente y contraste del patrón calculado con resultados CSI."""

import math

from axis.data.csi_api import arrays, checked
from axis.data.plate_capture import capture_selected_table
from axis.data.plate_forces import CSI_UNITS, FORCE_TF
from axis.data.seismic_capture import story_shears
from axis.data.seismic_definitions import model_context


def analyze_seismic(sap, plan, *, reader=None):
    reader = reader or capture_selected_table
    snapshot = plan["snapshot"]
    if model_context(sap) != snapshot["model"] or sap.GetPresentUnits() != snapshot["native_units"]:
        raise ValueError("El modelo o las unidades cambiaron antes del análisis.")
    flags = dict(arrays(sap.Analyze.GetRunCaseFlag(), "selección de análisis"))
    wanted = {case for case, selected in flags.items() if selected} | set(plan["patterns"])
    wanted.update(snapshot["spectra"].values())
    wanted.update(snapshot["statics"].values())
    wanted.update(member["name"] for combo in plan["combinations"].values() for member in combo["members"])
    try:
        for case in wanted:
            checked(sap.Analyze.SetRunCaseFlag(case, True), "seleccionar " + case)
        checked(sap.Analyze.RunAnalysis(), "ejecutar análisis")
        statuses = dict(arrays(sap.Analyze.GetCaseStatus(), "estados posteriores"))
        if not sap.GetModelIsLocked() or any(statuses.get(case) != 4 for case in wanted):
            raise ValueError("Hay casos sin terminar; no se verifican los resultados.")
        if model_context(sap) != snapshot["model"] or sap.GetPresentUnits() != snapshot["native_units"]:
            raise ValueError("El modelo o las unidades cambiaron durante el análisis.")
        frame, _ = reader(sap, "Story Forces", [], cases=sorted(wanted))
        factor = FORCE_TF[CSI_UNITS[sap.GetPresentUnits()][0]]
        maximum_error = 0.0
        for name, pattern in plan["patterns"].items():
            axis = pattern["direction"]
            actual = story_shears(frame, snapshot["stories"], name, axis, factor, spectral=False)
            for row in plan["directions"][axis]["rows"]:
                target = row["target_shear_tf"]
                error = abs(actual[row["story"]] - target)
                maximum_error = max(maximum_error, error)
                if not math.isclose(actual[row["story"]], target, rel_tol=1e-4, abs_tol=0.002):
                    raise ValueError(f"El cortante obtenido de {name}, {row['story']}, no reproduce el patrón adoptado.")
        for axis in ("X", "Y"):
            source = story_shears(frame, snapshot["stories"], snapshot["spectra"][axis], axis, factor, spectral=True)
            if any(not math.isclose(source[story], value, rel_tol=1e-4, abs_tol=0.002)
                   for story, value in snapshot["shears"][axis].items()):
                raise ValueError("La respuesta espectral cambió tras editar el modelo; regenere el patrón con los resultados actuales.")
            static = story_shears(frame, snapshot["stories"], snapshot["statics"][axis], axis, factor, spectral=False)
            first = min(snapshot["stories"], key=lambda name: snapshot["stories"][name]["elevation_m"])
            if not math.isclose(static[first], snapshot["static_base"][axis], rel_tol=1e-4, abs_tol=0.002):
                raise ValueError("Cambió la referencia de cortante mínimo; repita el análisis sísmico y regenere las fuerzas.")
        return dict(status="ANALIZADO_Y_CONTRASTADO", maximum_shear_error_tf=maximum_error, cases=sorted(wanted))
    finally:
        errors = []
        for case, selected in flags.items():
            try:
                checked(sap.Analyze.SetRunCaseFlag(case, selected), "restaurar selección de " + case)
            except Exception as exc:
                errors.append(str(exc))
        if errors:
            raise ValueError("No se restauró la selección de análisis: " + "; ".join(errors))
