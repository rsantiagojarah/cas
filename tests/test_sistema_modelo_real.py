"""Regresion con el corte real ETABS_3, exportado en tonf y m."""
import json
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest

from axis.data.etabs_source import EtabsSource
from axis.sismico.sistema_estructural import clasificar_datos_sistema
from axis.sismico.sistema_clasificacion import verificar_r0
from axis.sismico.flujo_sismo_2026 import ejecutar_pasos_con_fuente


def datos_reales():
    d = json.loads((Path(__file__).parent / "fixtures/sistema_etabs_3.json").read_text(encoding="utf-8"))
    for campo in ("columnas", "fuerzas_muros", "story_forces"):
        d[campo] = pd.DataFrame(d[campo])
    return d


def test_modelo_real_recupera_dual_x_y_no_inventa_material_y():
    r = clasificar_datos_sistema(datos_reales())
    x, y = r["direcciones"]["x"], r["direcciones"]["y"]
    assert x["sistema"] == "dual"
    assert x["pct_muros"] == pytest.approx(62.0244, abs=0.001)
    assert x["columnas"] == pytest.approx(24.0274)
    assert abs(x["error_equilibrio"]) < 0.001
    assert y["estado"] == "pendiente"
    assert y["pct_muros"] == pytest.approx(93.9173, abs=0.001)
    assert "ALBAÑILERIA" in " ".join(y["motivos"])


def test_modelo_real_material_declarado_distingue_albanileria():
    d = datos_reales()
    for m in d["muros"].values():
        if m["nombre_material"] == "ALBAÑILERIA":
            m["material"] = "albanileria"
    r = clasificar_datos_sistema(d)
    assert r["sistema_y"] == "albanileria"
    assert verificar_r0(r, "y", 3, "albanileria")["estado"] == "compatible"


def test_flujo_2026_conserva_clasificacion_y_bloquea_r0_incompatible():
    source = EtabsSource()
    r = clasificar_datos_sistema(datos_reales())
    with patch.object(source, "get_clasificacion_sistema", return_value=r), \
         patch.object(source, "get_periodo_fundamental", return_value=None), \
         patch.object(source, "get_masa_participante", return_value=None), \
         patch.object(source, "get_peso_edificio", return_value=None), \
         patch.object(source, "get_story_forces_estatico", return_value=None), \
         patch.object(source, "get_story_forces_dinamico", return_value=None), \
         patch.object(source, "get_cortante_minima", return_value=None), \
         patch.object(source, "get_distorsion", return_value=None):
        resultado = ejecutar_pasos_con_fuente(source, "X", 4, "C", "s2", 8, 1, 1, "concreto_armado")
    assert resultado["cl"]["sistema_x"] == "dual"
    assert resultado["verificacion_sistema"]["estado"] == "incompatible"


def test_legacy_y_2026_reexportan_el_mismo_clasificador():
    from axis.sismico.etapa4_validacion import clasificar_sistema_estructural_etabs as legacy
    from axis.sismico.etapa4_validacion_2026 import clasificar_sistema_estructural_etabs as nuevo
    assert legacy is nuevo
