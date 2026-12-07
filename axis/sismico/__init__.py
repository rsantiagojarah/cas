"""Exports públicos compatibles, resueltos sin cargar adaptadores al importar el paquete."""

from importlib import import_module

_TARGETS = {
    "FACTOR_ZONA": "axis.sismico.tables_e030:FACTOR_ZONA",
    "FACTOR_SUELO_S": "axis.sismico.tables_e030:FACTOR_SUELO_S",
    "PERIODOS_TP_TL": "axis.sismico.tables_e030:PERIODOS_TP_TL",
    "FACTOR_USO": "axis.sismico.tables_e030:FACTOR_USO",
    "FACTOR_R0": "axis.sismico.tables_e030:FACTOR_R0",
    "DISTORSION_MAXIMA": "axis.sismico.tables_e030:DISTORSION_MAXIMA",
    "factor_amplificacion_c": "axis.sismico.etapa1_peligro:factor_amplificacion_c",
    "tabla_c_vs_t": "axis.sismico.etapa1_peligro:tabla_c_vs_t",
    "parametros_sitio": "axis.sismico.etapa1_peligro:parametros_sitio",
    "coeficiente_reduccion_r": "axis.sismico.etapa2_edificio:coeficiente_reduccion_r",
    "periodo_fundamental_etabs": "axis.sismico.etapa3_analisis:periodo_fundamental_etabs",
    "masa_participante_etabs": "axis.sismico.etapa3_analisis:masa_participante_etabs",
    "peso_edificio_etabs": "axis.sismico.etapa3_analisis:peso_edificio_etabs",
    "story_forces_estatico_etabs": "axis.sismico.etapa3_analisis:story_forces_estatico_etabs",
    "story_forces_dinamico_etabs": "axis.sismico.etapa3_analisis:story_forces_dinamico_etabs",
    "verificar_cortante_minima_etabs": "axis.sismico.etapa3_analisis:verificar_cortante_minima_etabs",
    "cortante_basal_paso10_etabs": "axis.sismico.etapa3_analisis:cortante_basal_paso10_etabs",
    "clasificar_sistema_estructural_etabs": "axis.sismico.etapa4_validacion:clasificar_sistema_estructural_etabs",
    "distorsion_admisible_etabs": "axis.sismico.etapa4_validacion:distorsion_admisible_etabs",
    "separacion_edificios": "axis.sismico.etapa4_validacion:separacion_edificios",
}

__all__ = list(_TARGETS)


def __getattr__(name):
    if name not in _TARGETS:
        raise AttributeError(name)
    module, attribute = _TARGETS[name].split(":")
    return getattr(import_module(module), attribute)
