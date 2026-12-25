"""Inventario de funciones: consultar no importa implementaciones opcionales."""

from axis.core.loading import disabled_features
from axis.features.catalog import discover_features


def feature_status(arguments):
    features, problems = discover_features()
    disabled = disabled_features()
    lines = ["Funciones de CAS (implementaciones cargadas bajo demanda):"]
    for feature in features:
        state = "esencial" if feature.essential else ("deshabilitada" if feature.name in disabled else "habilitada")
        lines.append(f"- {feature.name}: {state}; {len(feature.commands)} comandos; {len(feature.operations)} operaciones")
    lines.extend(f"- Descriptor {name}: {error}" for name, error in problems)
    lines.append("Deshabilitar: CAS_DISABLED_FEATURES=muros,columnas (separadas por coma).")
    return "\n".join(lines)
