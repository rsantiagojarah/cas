"""Compatibilidad de la consulta de capacidad y de los ejes locales de columnas."""

from unittest.mock import patch
import pandas as pd
import pytest
from axis.cli import muros_capacity as capacity
from axis.columnas.analysis import InteractionSurface, _get_mn
from axis.cli.muros_import import coverage_issues


def surface_points():
    return [
        dict(angle=angle, p=p, m2=m2 * scale, m3=m3 * scale)
        for angle, m2, m3 in ((0, 0, 10), (90, 1, 0), (180, 0, -2), (270, -3, 0))
        for p, scale in ((-100, 0), (0, 1), (100, 0))
    ]


def test_capacity_uses_signed_direction_and_all_supplied_seismic_directions():
    assignment = dict(muro="TEST", Diagrama_Nominal="SEC", EjesConfirmados=True, Giro=0, Origen2=0, Origen3=0)
    rows = [
        dict(Story="Azotea", P=0, V2=1, M2=0, M3=1, **{"Output Case": "0.9CM+SX"}),
        dict(Story="Azotea", P=0, V2=-10, M2=0, M3=-1, **{"Output Case": "0.9CM+SY"}),
    ]
    frame = pd.DataFrame(rows)
    with (
        patch.object(capacity, "read_csv", return_value=[assignment]),
        patch.object(capacity, "read_json", return_value={"SEC_nominal": surface_points()}),
    ):
        amplified, original = capacity._max_vu_cap_por_piso_desde_combinaciones_sx(
            frame, object(), "TEST", 6, [dict(piso=1, Story="Azotea", hm=300)], 200
        )
    assert amplified[1] == pytest.approx(20000)
    assert original[1] == pytest.approx(10000)
    assert frame.to_dict("records") == rows


def test_uniaxial_helpers_do_not_swap_local_m2_and_m3():
    surface = InteractionSurface(surface_points())
    assert _get_mn(surface, 0, 1, "m2") == pytest.approx(1)
    assert _get_mn(surface, 0, -1, "m2") == pytest.approx(-3)
    assert _get_mn(surface, 0, 1, "m3") == pytest.approx(10)
    assert _get_mn(surface, 0, -1, "m3") == pytest.approx(-2)


def test_partial_combinations_and_end_stations_are_reported():
    rows = [{"Story": "Azotea", "Output Case": "0.9CM+SX", "Location": "Bottom"}]
    assert "faltan 9" in coverage_issues(rows)[0]
