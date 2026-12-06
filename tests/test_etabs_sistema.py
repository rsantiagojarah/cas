"""Contrato COM y particularidades de los ejes de nudos ETABS 19."""
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
import pytest

from axis.data.etabs_sistema import leer_datos_sistema, matriz_nudo


@pytest.mark.parametrize("angulos,vector", [((0, 0, 0), [1, 0, 0]), ((90, 0, 0), [0, 1, 0]),
                                           ((0, 90, 0), [0, 0, -1])])
def test_etabs19_matriz_cero_requiere_angulos_verificados(angulos, vector):
    sap = Mock()
    sap.PointObj.GetTransformationMatrix.return_value = [[0]*9, 0]
    sap.PointObj.GetLocalAxes.return_value = [*angulos, False, 0]
    matriz = matriz_nudo(sap, "N").reshape(3, 3)
    np.testing.assert_allclose(matriz @ [1, 0, 0], vector, atol=1e-12)


def test_ejes_avanzados_sin_matriz_no_se_adivinan():
    sap = Mock()
    sap.PointObj.GetTransformationMatrix.return_value = [[0]*9, 0]
    sap.PointObj.GetLocalAxes.return_value = [0, 0, 0, True, 0]
    with pytest.raises(ValueError, match="avanzados"):
        matriz_nudo(sap, "N")


def test_lectura_restaura_unidades_incluso_si_falla():
    sap = Mock()
    sap.GetPresentUnits.return_value = 1
    sap.SetPresentUnits.return_value = 0
    with patch("axis.data.etabs_sistema.conectar_con_etabs", return_value=(sap, None, None)), \
         patch("axis.data.etabs_sistema._leer", side_effect=ValueError("sin resultados")):
        with pytest.raises(ValueError, match="sin resultados"):
            leer_datos_sistema()
    assert sap.SetPresentUnits.call_args_list[-1].args == (1,)


def test_importacion_directa_no_depende_del_orden_de_modulos():
    root = Path(__file__).resolve().parents[1]
    resultado = subprocess.run([sys.executable, "-B", "-c", "from axis.data.etabs_sistema import leer_datos_sistema"],
                               cwd=root, capture_output=True, text=True)
    assert resultado.returncode == 0, resultado.stderr
