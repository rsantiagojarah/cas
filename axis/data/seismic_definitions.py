"""Definiciones nativas requeridas para un patrón direccional estático inequívoco."""

import math
from pathlib import Path

from axis.data.csi_api import arrays, names, values


def model_context(sap):
    full = Path(sap.GetModelFilename(True))
    name = Path(sap.GetModelFilename(False)).name
    if not name or not str(full.parent) or name.lower() in ("untitled", "(untitled)"):
        raise ValueError("Guarde el modelo de ETABS antes de capturar su procedencia.")
    path = full.parent / name
    if path.suffix.lower() != ".edb":
        raise ValueError("Se requiere un modelo ETABS guardado como .EDB.")
    return {"path": str(path.resolve()).casefold()}


def validate_source_cases(sap, spectra, statics):
    status = dict(arrays(sap.Analyze.GetCaseStatus(), "estados de análisis"))
    definitions = {}
    for axis in ("X", "Y"):
        dynamic, static = spectra[axis], statics[axis]
        if status.get(dynamic) != 4 or status.get(static) != 4:
            raise ValueError(f"Faltan resultados terminados de {dynamic} o {static}.")
        if int(values(sap.LoadCases.GetTypeOAPI(dynamic), dynamic)[0]) != 4:
            raise ValueError(f"{dynamic} no es un caso espectral.")
        spectrum = sap.LoadCases.ResponseSpectrum
        loads = arrays(spectrum.GetLoads(dynamic), f"componentes de {dynamic}")
        if len(loads) != 1:
            raise ValueError(f"{dynamic}: se requiere una sola componente global; no se descompone SRSS direccional.")
        direction, function, scale, coordinate_system, angle = loads[0]
        if (direction != ("U1" if axis == "X" else "U2") or coordinate_system not in ("Global", "GLOBAL")
                or not math.isfinite(angle) or not math.isclose(angle % 360, 0, abs_tol=1e-8)
                or not math.isfinite(scale) or scale <= 0):
            raise ValueError(f"{dynamic}: excitación global, ángulo cero y factor positivo obligatorios.")
        eccentricity = values(spectrum.GetEccentricity(dynamic), "excentricidad espectral")[0]
        overrides = values(spectrum.GetDiaphragmEccentricityOverride(dynamic), "excentricidades por diafragma")
        if eccentricity != 0 or overrides[0] != 0:
            raise ValueError(f"{dynamic}: use un caso sin torsión accidental; se agregará en los patrones estáticos.")
        if int(values(sap.LoadCases.GetTypeOAPI(static), static)[0]) != 1:
            raise ValueError(f"{static} debe ser estático lineal.")
        initial = values(sap.LoadCases.StaticLinear.GetInitialCase(static), "condición inicial")[0]
        static_loads = arrays(sap.LoadCases.StaticLinear.GetLoads(static), f"componentes de {static}")
        if str(initial or "").casefold() not in ("", "none", "zero") or len(static_loads) != 1:
            raise ValueError(f"{static}: referencia basal sin condición inicial y con un solo patrón.")
        kind, pattern, factor = static_loads[0]
        if kind != "Load" or factor <= 0 or not math.isfinite(factor):
            raise ValueError(f"{static}: patrón estático de referencia inválido.")
        if values(sap.LoadPatterns.GetLoadType(pattern), pattern)[0] != 5:
            raise ValueError(f"{static}: la referencia basal debe utilizar un patrón sísmico.")
        definitions[axis] = dict(spectrum=dynamic, static=static, function=function, scale=scale,
                                 components=[list(loads[0])], static_components=[list(static_loads[0])])
    return definitions


def read_combinations(sap, spectra):
    result = {}
    for name in names(sap.RespCombo.GetNameList(), "combinaciones"):
        members = [dict(kind=int(kind), name=child, factor=float(factor))
                   for kind, child, factor in arrays(sap.RespCombo.GetCaseList(name), name)]
        if any(member["name"] in spectra.values() for member in members):
            result[name] = dict(type=int(values(sap.RespCombo.GetTypeCombo(name), name)[0]), members=members)
    return result
