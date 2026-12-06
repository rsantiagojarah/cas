"""Asociacion de cada caso espectral con su caso modal real en ETABS."""
from axis.data.etabs_connection import conectar_con_etabs


def obtener_casos_modales(log=True):
    casos = {"x": None, "y": None}
    try:
        conexion = conectar_con_etabs()
        if conexion is None:
            return casos
        espectros = conexion[0].LoadCases.ResponseSpectrum
        for eje, nombre in (("x", "SPX"), ("y", "SPY")):
            try:
                resultado = espectros.GetModalCase(nombre)
                if resultado is None or resultado[-1] != 0 or not str(resultado[0] or "").strip():
                    raise ValueError(f"{nombre}: no se pudo identificar el caso modal asociado.")
                casos[eje] = str(resultado[0]).strip()
            except Exception as exc:
                if log:
                    print(f"Caso modal sin verificar: {exc}")
    except Exception as exc:
        if log:
            print(f"No se pudieron consultar los casos modales: {exc}")
    return casos
