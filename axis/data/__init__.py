"""Exports públicos compatibles, resueltos sin cargar adaptadores al importar el paquete."""

from importlib import import_module

_TARGETS = {
    "conectar_con_etabs": "axis.data.etabs_connection:conectar_con_etabs",
    "verificar_etabs_disponible": "axis.data.etabs_connection:verificar_etabs_disponible",
    "ETABS_AVAILABLE": "axis.data.etabs_connection:ETABS_AVAILABLE",
    "get_table": "axis.data.etabs_table_reader:get_table",
    "clear_table_cache": "axis.data.etabs_table_reader:clear_table_cache",
    "DataSource": "axis.data.source:DataSource",
}

__all__ = list(_TARGETS)


def __getattr__(name):
    if name not in _TARGETS:
        raise AttributeError(name)
    module, attribute = _TARGETS[name].split(":")
    return getattr(import_module(module), attribute)
