"""Instantánea sísmica de solo lectura: unidades y selecciones nativas conservadas."""

from datetime import datetime, timezone
import math

from axis.data.csi_api import names, values
from axis.data.plate_capture import capture_selected_table
from axis.data.plate_forces import CSI_UNITS, FORCE_TF, LENGTH_M
from axis.data.plate_stories import lowest_story, read_story_metadata
from axis.data.seismic_definitions import model_context, read_combinations, validate_source_cases


def normalized_rows(frame):
    if frame is None or frame.empty:
        raise ValueError("ETABS no devolvió resultados tabulares; ejecute el análisis del modelo.")
    columns = {column: str(column).replace(" ", "").replace("_", "").casefold() for column in frame.columns}
    if len(set(columns.values())) != len(columns):
        raise ValueError("La tabla contiene columnas ambiguas.")
    return frame.rename(columns=columns).fillna("").to_dict("records")


def story_shears(frame, stories, case, axis, factor, *, spectral):
    groups = {story: [] for story in stories}
    for row in normalized_rows(frame):
        if row.get("outputcase") != case or str(row.get("location", "")).casefold() != "bottom":
            continue
        story = row.get("story")
        if story not in groups:
            continue
        step = str(row.get("steptype", "")).casefold()
        if step not in (("", "max", "min") if spectral else ("",)):
            raise ValueError(f"{case}: tipo de paso no admitido: {step}.")
        value = float(row["vx" if axis == "X" else "vy"]) * factor
        if not math.isfinite(value):
            raise ValueError(f"Cortante no finito en {case}, {story}.")
        groups[story].append((step, value))
    result = {}
    for story, entries in groups.items():
        steps = [step for step, _ in entries]
        if not entries or len(set(steps)) != len(steps) or (len(steps) > 1 and set(steps) != {"max", "min"}):
            raise ValueError(f"{case}: resultados ausentes, repetidos o ambiguos en {story}.")
        result[story] = max(abs(value) for _, value in entries)
    return result


def diaphragms_from_model(sap, frame, stories, length_m):
    groups = {story: [] for story in stories}
    for row in normalized_rows(frame):
        if row.get("story") in groups:
            groups[row["story"]].append(row)
    result = {}
    for story, rows in groups.items():
        if len(rows) != 1:
            raise ValueError(f"{story}: se requiere un único diafragma por piso; no se inventa reparto entre diafragmas.")
        row = rows[0]
        name = row.get("diaphragm", row.get("diaph", ""))
        if not name or values(sap.Diaphragm.GetDiaphragm(name), name)[0]:
            raise ValueError(f"{story}: se requiere un diafragma rígido identificado.")
        points = names(sap.PointObj.GetNameListOnStory(story), f"puntos de {story}")
        coordinates = [values(sap.PointObj.GetCoordCartesian(point), point)[:3] for point in points]
        if len(coordinates) < 3 or not all(math.isfinite(number) for point in coordinates for number in point):
            raise ValueError(f"{story}: faltan coordenadas para determinar las dimensiones en planta.")
        width_x = (max(point[0] for point in coordinates) - min(point[0] for point in coordinates)) * length_m
        width_y = (max(point[1] for point in coordinates) - min(point[1] for point in coordinates)) * length_m
        cm_x, cm_y = float(row["xcm"]) * length_m, float(row["ycm"]) * length_m
        if width_x <= 0 or width_y <= 0 or not all(map(math.isfinite, (cm_x, cm_y))):
            raise ValueError(f"{story}: dimensión o centro de masa inválido.")
        result[story] = dict(name=name, cm_x_m=cm_x, cm_y_m=cm_y, width_x_m=width_x, width_y_m=width_y)
    return result


def capture_seismic(*, sap=None, reader=None, spectra=None, statics=None, combination_spectra=None):
    if sap is None:
        from axis.data.etabs_connection import conectar_con_etabs

        connection = conectar_con_etabs(preserve_units=True)
        if connection is None:
            raise ValueError("ETABS no disponible; abra un modelo guardado y analizado.")
        sap = connection[0]
    reader = reader or capture_selected_table
    spectra = spectra or {"X": "SPX", "Y": "SPY"}
    statics = statics or {"X": "SISMOX", "Y": "SISMOY"}
    combination_spectra = combination_spectra or spectra
    unit, context, locked = int(sap.GetPresentUnits()), model_context(sap), bool(sap.GetModelIsLocked())
    if not locked or unit not in CSI_UNITS:
        raise ValueError("Se requiere un modelo analizado, bloqueado y con unidades CSI reconocidas.")
    if not names(sap.PointObj.GetNameList(), "puntos del modelo"):
        raise ValueError("El modelo está vacío; una plantilla no proporciona resultados sísmicos.")
    force_unit, length_unit = CSI_UNITS[unit]
    force_tf, length_m = FORCE_TF[force_unit], LENGTH_M[length_unit]
    metadata = read_story_metadata(sap, length_m)
    stories = {name: dict(elevation_m=row["elevation_cm"] / 100, height_m=row["height_cm"] / 100)
               for name, row in metadata.items() if row["height_cm"] > 0}
    if not stories:
        raise ValueError("No hay pisos físicos con altura positiva.")
    definitions = validate_source_cases(sap, spectra, statics)
    selected = list(spectra.values()) + list(statics.values())
    forces, selection = reader(sap, "Story Forces", [], cases=selected)
    centers, _ = reader(sap, "Centers Of Mass And Rigidity", [], cases=selected)
    shears, bases = {}, {}
    first = lowest_story(metadata)
    for axis in ("X", "Y"):
        shears[axis] = story_shears(forces, stories, spectra[axis], axis, force_tf, spectral=True)
        bases[axis] = story_shears(forces, stories, statics[axis], axis, force_tf, spectral=False)[first]
        cross = story_shears(forces, stories, statics[axis], "Y" if axis == "X" else "X", force_tf, spectral=False)[first]
        if cross > max(0.002, bases[axis] * 1e-6):
            raise ValueError(f"{statics[axis]} no es una referencia basal independiente de {axis}.")
    result = dict(schema_version=1, captured_utc=datetime.now(timezone.utc).isoformat(), model=context,
                  native_units=unit, normalized_units="tf, m", stories=stories, shears=shears, static_base=bases,
                  spectra=spectra, combination_spectra=combination_spectra, statics=statics, definitions=definitions, selection=selection,
                  diaphragms=diaphragms_from_model(sap, centers, stories, length_m),
                  combinations=read_combinations(sap, combination_spectra))
    if (unit, context, locked) != (int(sap.GetPresentUnits()), model_context(sap), bool(sap.GetModelIsLocked())):
        raise ValueError("El modelo, las unidades o su bloqueo cambiaron durante la captura.")
    return result, sap
