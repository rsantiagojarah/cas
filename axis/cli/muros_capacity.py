"""Demandas de corte por capacidad; conserva referencias y signos ETABS."""

from axis.data.etabs_table_reader import get_table
from axis.core.database import read_csv
from axis.core.database import read_json
from axis.core.exceptions import InvalidInput
from axis.cli.muros_import import normalize_pier_forces
from axis.interaction import InteractionSurface
from axis.muros.coordinates import assignment_transform
from axis.muros.amplification import critical_height, capacity_factor


def _filtrar_pier_forces(pier_name):
    return normalize_pier_forces(get_table("Pier Forces", log=True), pier_name), str(pier_name).strip()


def _max_vu_cap_por_piso_desde_combinaciones_sx(df, pp, nombre, R, pisos_raw, lm_cm, sismo_dir="SX"):
    """Contrato compatible: comprueba ambas direcciones suministradas y ambos extremos.

    sismo_dir no gira ejes ni determina el sentido de flexión; cada fila usa M2/M3.
    """
    assignments = read_csv(pp, "muro_asignaciones")
    assignment = next((a for a in assignments if a.get("muro") == nombre), {})
    points = (read_json(pp, "diagramas.json") or {}).get(f"{assignment.get('Diagrama_Nominal', '')}_nominal")
    if not points:
        raise InvalidInput("Falta el diagrama nominal para corte por capacidad.")
    try:
        surface = InteractionSurface(points)
        transform = assignment_transform(assignment)
    except ValueError as exc:
        raise InvalidInput(str(exc)) from exc
    mapping = {str(f.get("Story", "")): int(f["piso"]) for f in pisos_raw}
    if "" in mapping:
        raise InvalidInput("Falta correspondencia física de pisos; reimporte las fuerzas.")
    records = df.to_dict("records")
    critical = critical_height(records, pisos_raw, lm_cm)
    maxima, analysis = {}, {}
    for force in records:
        number = mapping.get(str(force["Story"]))
        if number is None:
            raise InvalidInput(f"Piso desconocido: {force['Story']}")
        height = sum(float(f["hm"]) for f in pisos_raw if int(f["piso"]) < number) / 100
        factor, _, evaluated = capacity_factor(force, surface, transform, R, height < critical)
        if not evaluated:
            raise InvalidInput("Corte por capacidad indeterminado para una de las demandas.")
        shear = abs(float(force["V2"])) * 1000
        maxima[number] = max(maxima.get(number, 0), shear * factor)
        analysis[number] = max(analysis.get(number, 0), shear)
    return maxima, analysis
