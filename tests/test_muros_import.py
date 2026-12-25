"""Fuerzas de origen inalteradas y datos incompletos rechazados."""

import pandas as pd
import pytest
from axis.core.exceptions import InvalidInput
from axis.cli.muros_import import normalize_pier_forces
from axis.cli.handlers_muros import _envolvente_por_piso


def forces():
    return pd.DataFrame(
        [
            dict(
                Story="Azotea",
                Pier="MEX-1",
                **{
                    "Output Case": "0.9CM+SX",
                    "Location": location,
                    "P": p,
                    "V2": -4,
                    "V3": 1,
                    "T": -2,
                    "M2": -3,
                    "M3": m,
                },
            )
            for location, p, m in (("Top", -10, 5), ("Bottom", 2, -20))
        ]
    )


def test_import_preserves_signs_and_both_end_stations():
    original = forces()
    frame = normalize_pier_forces(original, "MEX-1")
    assert list(frame["P"]) == [-10, 2]
    assert list(frame["M2"]) == [-3, -3]
    assert list(frame["M3"]) == [5, -20]
    assert set(frame["Location"]) == {"Top", "Bottom"}
    assert original.equals(forces())


@pytest.mark.parametrize("key,value", [("P", "bad"), ("M2", float("nan")), ("M3", float("inf"))])
def test_bad_forces_are_not_silently_coerced(key, value):
    frame = forces().astype(object)
    frame.loc[0, key] = value
    with pytest.raises(InvalidInput):
        normalize_pier_forces(frame, "MEX-1")


def test_missing_moment_component_is_not_assumed_zero():
    with pytest.raises(InvalidInput, match="M2"):
        normalize_pier_forces(forces().drop(columns=["M2"]), "MEX-1")


def test_duplicate_identity_is_rejected():
    frame = forces()
    with pytest.raises(InvalidInput, match="duplicadas"):
        normalize_pier_forces(pd.concat([frame, frame.iloc[:1]]), "MEX-1")


def test_reference_floor_keeps_one_real_force_tuple_and_physical_story_name():
    frame = normalize_pier_forces(forces(), "MEX-1")
    floor = _envolvente_por_piso(frame, "MEX-1", {"Azotea": 3}, {"Azotea": 9})[0]
    assert (floor["Pu"], floor["Vu"], floor["Mu"]) == (2, -4, -20)
    assert floor["Story"] == "Azotea"
