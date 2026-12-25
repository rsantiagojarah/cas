"""Datos analíticos de columnas ficticias; ningún caso conecta ETABS/CAD."""
from axis.columnas.axes import vertical_frame


def settings(**updates):
    row = dict(story="S1", unique_name="C1", mode="design", rectangular_confirmed=True,
               cover_cm=3, diameter_mm=10, fyt=4200, spacing_step_cm=1, minimum_spacing_cm=5,
               legs2=4, legs3=4, hx2_cm=20, hx3_cm=20, clear_height_cm=300,
               d2_cm=24, d3_cm=32, db_min_mm=12.7, db_max_mm=12.7, gravity_shear2_tf=0, gravity_shear3_tf=0)
    row.update(updates)
    return row


def inputs(system="porticos", **updates):
    forces = [dict(Story="S1", Unique_Name="C1", Station=station, Output_Case="U", Step_Type="", Step_Number="",
                   P=pressure, M2=1, M3=-2, V2=shear, V3=-3, T=0)
              for station, pressure, shear in ((0, -100, 5), (3, -50, -4))]
    nominal = [dict(angle=angle, p=p, m2=m2*factor, m3=m3*factor)
               for angle, m2, m3 in ((0, 0, 20), (90, 8, 0), (180, 0, -12), (270, -8, 0))
               for p, factor in ((-1000, 0), (0, 1), (1000, 0))]
    result = dict(col_esfuerzos=forces, col_props=[dict(Story="S1", Unique_Name="C1", fc=210, h2=30, h3=40, Ag=1200)],
                  col_asignaciones=[dict(Unique_Name="C1", Diagrama_Nominal="SEC", Diagrama_Ultimo="SEC",
                                        EjesConfirmados=True, Giro=0, Origen2=0, Origen3=0)],
                  axes={"C1": vertical_frame(0)}, diagramas={"SEC_nominal": nominal},
                  shear=dict(version=1, concrete_type="normal", systems=dict(X=system, Y=system), columns=[settings()]))
    result.update(updates)
    return result


def context():
    return dict(combinations={"U": dict(type=0, members=[dict(kind=0, name="G", factor=1.25),
                                                        dict(kind=0, name="S", factor=1)])},
                cases={"G": dict(type=1, seismic=False), "S": dict(type=1, seismic=True)})
