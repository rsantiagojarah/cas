"""Compatibilidad de imports; las implementaciones se cargan solo al solicitarlas."""

from importlib import import_module

_TARGETS = {
    "cortante_viga": "axis.operations.cortante:cortante_viga",
    "cortante_calc": "axis.operations.cortante:cortante_calc",
    "cortante_losa": "axis.operations.cortante:cortante_losa",
    "flexion_viga": "axis.operations.flexion:flexion_viga",
    "flexion_losa": "axis.operations.flexion:flexion_losa",
    "inercia_fisurada": "axis.operations.inercia_fisurada:inercia_fisurada",
    "diseno_muro": "axis.operations.muros_diseno:diseno_muro",
    "diseno_muro_multi": "axis.operations.muros_diseno:diseno_muro_multi",
    "predimension_muro_nucleo": "axis.operations.muros_nucleo:predimension_muro_nucleo",
    "test_operation": "axis.operations.placeholder:test_operation",
}


def __getattr__(name):
    if name not in _TARGETS:
        raise AttributeError(name)
    module, attribute = _TARGETS[name].split(":")
    return getattr(import_module(module), attribute)
