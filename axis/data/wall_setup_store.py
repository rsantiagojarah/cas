"""Compatibilidad de persistencia del asistente de muros con el adaptador común."""
import os  # Conserva el punto de sustitución usado por clientes/pruebas históricos.
from axis.data.config_store import load_setup as load_config, save_setup as save_config
from axis.data.plate_config import read_config, validate_config


def load_setup(path, *, reader=read_config):
    return load_config(path, reader=reader)


def save_setup(path, config, *, original=None, validator=validate_config):
    return save_config(path, config, original=original, validator=validator)
