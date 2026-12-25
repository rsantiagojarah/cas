"""Formato de controles de muros para la precisión de superficies compartida."""
from axis.sections.precision import mesh_accuracy as evaluate_accuracy
from axis.muros.plate_webs import check


def mesh_accuracy(engine, surface, force, ratio, design_capacity, cache, metadata):
    return evaluate_accuracy(engine, surface, force, ratio, design_capacity, cache, metadata, check=check)
