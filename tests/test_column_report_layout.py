"""Orden, énfasis y pertenencia sin perder la identidad de las filas de cálculo."""
from copy import deepcopy

from axis.reportes.column_template_tables import template_axes, template_matrices


def test_presentation_sorts_identifiers_and_highlights_the_same_saved_hypothesis():
    demands = [dict(Story="S1", Unique_Name=name, Tipo="T01", Caso="C01\nMax", Load_Case="ENV", Station=station,
                    Pu=-int(name), M2=station, M3=-station, Cap_Ultima=20, Ratio=ratio, Estado="CUMPLE")
               for name, ratio, station in (("10", .7, 0), ("2", .9, 3), ("1", .1, 1))]
    orders = [dict(row, Eje=axis, Lambda=30, Delta=1.1, Caso="CX Max" if axis == "X (M3)" else "CY Min")
              for row in demands for axis in ("X (M3)", "Y (M2)")]
    body = dict(matrices=[dict(rows=demands), {}, dict(rows=orders)], cases=[dict(source=demands[1])])
    before = deepcopy(body)
    pm, stability = template_matrices(body)
    assert [row["Unique_Name"] for row in pm["rows"]] == ["1", "2", "10"]
    assert [row["Unique_Name"] for row in stability["rows"]] == ["1", "2", "10"]
    assert pm["emphasize_rows"] == [1]
    for original in demands:
        rendered = next(row for row in pm["rows"] if row["Unique_Name"] == original["Unique_Name"])
        fields = ("Story", "Unique_Name", "Load_Case", "Station", "Pu", "M2", "M3", "Cap_Ultima", "Ratio", "Estado")
        assert all(rendered[field] == original[field] for field in fields)
    own_axes = stability["rows"][1]
    assert "CX Max; s=3 m" in own_axes["Delta_X"] and "CY Min; s=3 m" in own_axes["Delta_Y"]
    assert body == before


def test_grouping_members_preserves_each_story_and_confirmation_status():
    members = ["S1: 10", "S1: 2", "S1: 1", "S2: 3"]
    axes = dict(Tipo="T01", Giro=90, Origen2=.1, Origen3=-.2, Global2="1,0,0", Global3="0,1,0",
                Estado="NO CONFIRMADO", Members=members, Columnas="; ".join(members))
    body = dict(axes=dict(rows=[axes]), matrices=[dict(rows=[dict(Story="S1"), dict(Story="S2")])])
    before = deepcopy(body)
    row = template_axes(body)["rows"][0]
    assert row["Miembros"] == "NO CONFIRMADO\nS1: 1, 2, 10; S2: 3"
    assert (row["Giro"], row["Origen2"], row["Origen3"]) == (90, .1, -.2)
    assert body == before


def test_ambiguous_membership_keeps_the_original_identifier_text():
    axes = dict(Tipo="T01", Giro=0, Origen2=0, Origen3=0, Global2="1,0,0", Global3="0,1,0",
                Estado="CONFIRMADO", Members=["S1: C: 1"], Columnas="S1: C: 1")
    body = dict(axes=dict(rows=[axes]), matrices=[dict(rows=[dict(Story="S1")])])
    assert template_axes(body)["rows"][0]["Miembros"] == "CONFIRMADO\nS1: C: 1"
