"""Combinaciones estáticas firmadas: conserva gravedad y referencias originales."""

from itertools import product

from axis.sismico.estaticos_calculos import finite


def signed_combinations(originals, spectra, patterns, *, orthogonal=0.30):
    orthogonal = finite(orthogonal, "Factor ortogonal")
    if not 0 <= orthogonal <= 1:
        raise ValueError("Factor ortogonal debe estar entre cero y uno.")
    result = {}
    for index, (original, definition) in enumerate(sorted(originals.items()), 1):
        members = definition["members"]
        seismic = [member for member in members if member["name"] in spectra.values()]
        if not seismic:
            continue
        if definition["type"] != 0 or len(seismic) != 1 or any(member["kind"] != 0 for member in members):
            raise ValueError(f"{original}: se requiere combinación lineal directa con un solo caso espectral.")
        main = next(axis for axis, case in spectra.items() if case == seismic[0]["name"])
        cross = "Y" if main == "X" else "X"
        gravity = [dict(member) for member in members if member not in seismic]
        factor = finite(seismic[0]["factor"], "Factor espectral", positive=True)
        choices = [[name for name, value in patterns.items() if value["direction"] == axis] for axis in (main, cross)]
        if not orthogonal:
            choices[1] = [None]
        for primary, secondary in product(*choices):
            for main_sign, cross_sign in product((1, -1), (1, -1) if orthogonal else (1,)):
                label = f"CAS_ES_C{index:02d}_{primary[7:]}{'P' if main_sign > 0 else 'N'}"
                if secondary:
                    label += f"_{secondary[7:]}{'P' if cross_sign > 0 else 'N'}"
                adopted = gravity + [dict(kind=0, name=primary, factor=factor * main_sign)]
                if secondary:
                    adopted.append(dict(kind=0, name=secondary, factor=factor * orthogonal * cross_sign))
                result[label] = dict(type=0, source=original, members=adopted)
    if not result:
        raise ValueError("No hay combinaciones lineales directas que utilicen los casos espectrales seleccionados.")
    return result
