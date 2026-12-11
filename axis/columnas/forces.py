"""Demandas finales firmadas de todas las estaciones, sin factores unitarios supuestos."""
from axis.columnas.validation import is_pending, key, number, pending
from axis.columnas.demands import demand_key


def compute_final_forces(esfuerzos, delta_results):
    per_demand = any("Output_Case" in row for row in delta_results)
    identity = demand_key if per_demand else key
    factors = {identity(row): row for row in delta_results}
    results = []
    for row in esfuerzos:
        final = dict(row, Estado="VERIFICADO", Motivo="")
        try:
            if is_pending(row):
                raise ValueError(row.get("Motivo", "Demanda pendiente."))
            factor = factors.get(identity(row))
            if factor is None or is_pending(factor):
                raise ValueError(factor.get("Motivo", "Magnificación pendiente") if factor else "Sin propiedades o magnificación.")
            number(row.get("P"), "P")
            final["M2"] = number(row.get("M2"), "M2") * number(factor.get("Delta_Y"), "Delta_Y", positive=True)
            final["M3"] = number(row.get("M3"), "M3") * number(factor.get("Delta_X"), "Delta_X", positive=True)
            if per_demand:
                final.update(Bd=factor.get("Bd"), Bd_Source=factor.get("Bd_Source"), Pu_sost_tf=factor.get("Pu_sost_tf"))
        except (ValueError, TypeError) as exc:
            final.update(pending(exc))
        results.append(final)
    return results
