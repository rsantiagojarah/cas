"""Un único caso de uso de columnas; cálculos explícitos, cobertura y resultados persistentes."""
from copy import deepcopy
from collections import Counter
from time import perf_counter

from axis.columnas.analysis import (
    compute_q_table, compute_slenderness, compute_second_order, compute_cm, compute_delta,
    compute_final_forces, compute_nominal_moments, compute_seismic_states, compute_pm_verification, compute_pm_summary,
)
from axis.columnas.validation import key, number, pending
from axis.columnas.sustained import compute_bd
from axis.columnas.cm import compute_case_cm
from axis.columnas.limits import CALCULATION_VERSION
from axis.data.column_project import encode_csv, encode_json, fingerprint, publish, read_inputs


STAGES = ("q", "esbeltez", "segundo_orden", "cm", "delta", "esfuerzos_finales", "momentos_nominales",
          "estados_sismicos", "verificacion_pm", "resumen_pm")
FILES = dict(zip(STAGES, ("q_analysis", *STAGES[1:])))


def covered_demands(inputs, scope):
    forces = deepcopy(inputs["col_esfuerzos"])
    for row in forces:
        try:
            if not all(key(row)) or not str(row.get("Output_Case", "")).strip():
                raise ValueError("Falta columna, piso o combinación de la demanda.")
            number(row.get("Station"), "Station", nonnegative=True)
            for field in ("P", "M2", "M3"):
                number(row.get(field), field)
        except (ValueError, TypeError) as exc:
            row.update(pending(exc))
    expected = {key(row) for row in [*forces, *inputs["col_props"]]}
    cases = inputs.get("import", {}).get("combinations", [])
    for identity in sorted(expected):
        existing = [row for row in forces if key(row) == identity]
        missing = set(cases) - {row.get("Output_Case") for row in existing}
        for case in sorted(missing) or ([""] if not existing else []):
            forces.append({"Story": identity[0], "Unique_Name": identity[1], "Station": "", "Output_Case": case,
                           "Step_Type": "", "P": None, "M2": None, "M3": None, **pending("Sin demanda importada para esta combinación.")})
    if scope == "station0":
        selected = []
        for row in forces:
            try:
                if number(row.get("Station"), "Station", nonnegative=True) == 0:
                    selected.append(row)
            except (ValueError, TypeError):
                selected.append(row)
        for identity in expected - {key(row) for row in selected}:
            selected.append({"Story": identity[0], "Unique_Name": identity[1], "Station": 0, "Output_Case": "",
                             "Step_Type": "", "P": None, "M2": None, "M3": None, **pending("Sin Station 0.")})
        return selected
    return forces


def run_column_design(project, *, through="resumen_pm", scope="all", progress=None):
    if through not in STAGES or scope not in ("all", "station0"):
        raise ValueError("Etapa o alcance no reconocidos.")
    fiber_sections = {}
    def notify(stage, phase, **detail):
        if progress is not None:
            progress(dict(stage=stage, phase=phase, **detail))

    if STAGES.index(through) >= STAGES.index("momentos_nominales"):
        from axis.application.column_fibers import refresh_surfaces

        notify("superficies", "start")
        started = perf_counter()
        fiber_sections = refresh_surfaces(project)
        notify("superficies", "done", seconds=perf_counter()-started)
    inputs = read_inputs(project)
    signature = fingerprint(inputs)
    if not inputs["col_esfuerzos"] and not inputs["col_props"]:
        raise ValueError("Sin columnas preparadas; importe esfuerzos o defina propiedades.")
    forces = covered_demands(inputs, scope)
    props = deepcopy(inputs["col_props"])
    counts = Counter(key(row) for row in props)
    for row in props:
        if counts[key(row)] != 1:
            row.update(pending("Propiedades duplicadas para la misma columna y piso."))
    assignments = inputs["col_asignaciones"]
    section_geometry = fiber_sections or inputs.get("fibers", {}).get("sections", {})
    if section_geometry:
        from axis.columnas.fiber_properties import check_fiber_properties

        by_name = {str(row["Unique_Name"]).strip().upper(): row for row in assignments}
        for prop in props:
            assignment = by_name.get(key(prop)[1], {})
            bundle = section_geometry.get(assignment.get("Diagrama_Ultimo"))
            if bundle is not None:
                try:
                    prop.update(check_fiber_properties(prop, assignment, bundle))
                except (ValueError, TypeError, KeyError) as exc:
                    prop.update(pending(exc))
    nominal = {k[:-8]: v for k, v in inputs["diagramas"].items() if k.endswith("_nominal")}
    ultimate = {k[:-7]: v for k, v in inputs["diagramas"].items() if k.endswith("_ultimo")}
    r = inputs["col_factor_r"][0] if len(inputs["col_factor_r"]) == 1 else {}
    tables = {"props": deepcopy(props)}
    automatic_bd = any(prop.get("Bd_Mode") == "automatic" for prop in props)
    if automatic_bd:
        tables["bd"] = compute_bd(forces, props, inputs.get("bd", {}), inputs.get("col_casos_bd", []))
    jobs = (
        lambda: compute_q_table(inputs["col_story_forces"], inputs["col_drifts"], inputs["col_alturas"],
                                number(r.get("R_X"), "R_X", positive=True), number(r.get("R_Y"), "R_Y", positive=True)),
        lambda: compute_slenderness(forces, inputs["col_alturas"]),
        lambda: compute_second_order(tables["esbeltez"], props, tables["q"], inputs["axes"], forces),
        lambda: (compute_case_cm if automatic_bd else compute_cm)(forces, tables["segundo_orden"]),
        lambda: compute_delta(props, tables["cm"], forces, tables["segundo_orden"], bd_results=tables.get("bd")),
        lambda: compute_final_forces(forces, tables["delta"]),
        lambda: compute_nominal_moments(tables["esfuerzos_finales"], assignments, nominal, inputs["axes"]),
        lambda: compute_seismic_states(tables["momentos_nominales"]),
        lambda: compute_pm_verification(tables["esfuerzos_finales"], assignments, nominal, ultimate, props, fiber_sections,
                                        progress=lambda n, total: notify("verificacion_pm", "progress", completed=n, total=total)),
        lambda: compute_pm_summary(tables["verificacion_pm"]),
    )
    for stage, job in zip(STAGES, jobs):
        notify(stage, "start")
        started = perf_counter()
        try:
            tables[stage] = job()
        except (ValueError, TypeError, KeyError) as exc:
            if stage != "q":
                raise
            stories = sorted({key(row)[0] for row in forces})
            tables[stage] = [{"Story": story, "Direction": direction, "Classification": "SIN VERIFICAR", **pending(exc)}
                             for story in stories for direction in ("X", "Y")]
        notify(stage, "done", seconds=perf_counter()-started)
        if stage == "resumen_pm" and scope == "station0":
            for row in tables[stage]:
                if row["Cumple"] == "Si":
                    row.update(Cumple="SV", **pending("Alcance parcial Station 0; no verifica la columna completa."))
        if stage == through:
            break
    states = [row.get("Estado") for row in tables.get("resumen_pm", [])]
    shear_version = None
    if through == "resumen_pm" and inputs.get("shear"):
        from axis.columnas.shear import combined_summary, compute_column_shear
        from axis.columnas.shear_config import SHEAR_VERSION

        notify("cortante", "start")
        started = perf_counter()
        tables["cortante"], tables["resumen_cortante"] = compute_column_shear(inputs, scope=scope)
        tables["resumen_diseno"] = combined_summary(tables["resumen_pm"], tables["resumen_cortante"])
        states = [row["Estado"] for row in tables["resumen_diseno"]]
        shear_version = SHEAR_VERSION
        notify("cortante", "done", seconds=perf_counter()-started)
    state = "NO CUMPLE" if "NO CUMPLE" in states else "CUMPLE" if states and set(states) == {"CUMPLE"} else "SIN VERIFICAR"
    data = {"schema_version": 1, "calculation_version": CALCULATION_VERSION, "inputs_hash": signature, "inputs": inputs, "tables": tables,
            "through": through, "scope": scope, "state": state, "capacity_states_role": "información de resistencias Mn; no son demandas"}
    if shear_version:
        data.update(shear_calculation_version=shear_version, design_scope="flexocompresion_y_cortante")
    if fingerprint(read_inputs(project)) != signature:
        raise ValueError("Los datos cambiaron durante el cálculo; no se publicaron resultados.")
    files = {f"results/columnas/{FILES[stage]}.csv": encode_csv(rows) for stage, rows in tables.items() if stage in FILES}
    files["results/columnas/diseno.json"] = encode_json(data)
    if "bd" in tables:
        files["results/columnas/bd.csv"] = encode_csv(tables["bd"])
    for stage in ("cortante", "resumen_cortante", "resumen_diseno"):
        if stage in tables:
            files[f"results/columnas/{stage}.csv"] = encode_csv(tables[stage])
    publish(project, files)
    return data
