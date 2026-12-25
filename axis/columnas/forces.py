"""Demandas finales firmadas de todas las estaciones, sin factores unitarios supuestos."""
from axis.columnas.validation import is_pending, key, number, pending
from axis.columnas.demands import demand_key
from axis.columnas.limits import signed_minimum
from axis.columnas.validation import DesignFailure, failure, require_verified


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
            require_verified(factor, "Sin propiedades o magnificación válida.")
            compression = max(0.0, -number(row.get("P"), "P"))
            envelope = str(row.get("Step_Type", "")).strip().upper() in ("MAX", "MIN")
            for component, direction in (("M2", "Y"), ("M3", "X")):
                moment = number(row.get(component), component)
                delta = number(factor.get(f"Delta_{direction}"), f"Delta_{direction}", positive=True)
                field = f"Min_Ecc_{component}_m"
                eccentricity = number(factor.get(field, 0 if not compression else None), field, nonnegative=True)
                minimum = compression * eccentricity
                final[f"ETABS_{component}"] = row.get(component)
                final[f"{component}_Min_tf_m"] = minimum * delta
                final[field] = eccentricity * delta
                final[component] = (moment if envelope or not moment else signed_minimum(moment, minimum)[0]) * delta
            if per_demand:
                final.update(Bd=factor.get("Bd"), Bd_Source=factor.get("Bd_Source"), Pu_sost_tf=factor.get("Pu_sost_tf"))
        except DesignFailure as exc:
            final.update(failure(exc))
        except (ValueError, TypeError) as exc:
            final.update(pending(exc))
        results.append(final)
    return results
