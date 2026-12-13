"""Nombres técnicos, ubicación y parámetros para Word y Markdown."""
from axis.reportes.column_report_records import display


LABELS = {"Pu": "Pu [tf]", "Vus": "Vus [tf]", "Drift_R": "Δ/h amplificada", "Classification": "Clasificación",
          "k": "k", "lu": "lu [cm]", "I": "I [cm⁴]", "r": "r [cm]", "(k*lu)/r": "klu/r", "34-12(M1/M2)": "Límite de esbeltez",
          "Ignorar_2do_Orden": "Ignorar segundo orden", "Pu_total_tf": "Pu total [tf]", "Pu_sost_tf": "Pu sostenida [tf]",
          "EI_X": "EI X [kgf·cm²]", "EI_Y": "EI Y [kgf·cm²]", "Pc_X": "Pc X [kgf]", "Pc_Y": "Pc Y [kgf]",
          "Cm_X": "Cm X", "Cm_Y": "Cm Y", "Delta_X": "δ X", "Delta_Y": "δ Y", "P": "P ETABS [tf]",
          "ETABS_M2": "M2 original ETABS [tf·m]", "ETABS_M3": "M3 original ETABS [tf·m]", "M2": "M2 [tf·m]", "M3": "M3 [tf·m]",
          "M2_Min_tf_m": "M2 mínimo magnificado [tf·m]", "M3_Min_tf_m": "M3 mínimo magnificado [tf·m]",
          "Cap_Ultima": "Capacidad M a Pu constante [tf·m]", "Ratio": "Ratio radial PMM", "Metodo": "Procedimiento P-M",
          "M1_X": "M1 X [tf·m]", "M2_X": "M2 X [tf·m]", "M1_Y": "M1 Y [tf·m]", "M2_Y": "M2 Y [tf·m]"}


def parameter_rows(item):
    labels = dict(LABELS, Pu="Pu [kgf]") if item["Paso"] == "delta" else LABELS
    fields = []
    for field, value in item["Datos"].items():
        if field == "Bd_Source":
            continue
        if field == "Metodo":
            value = ("Envolvente biaxial Max/Min" if str(value).startswith("cota rectangular") else
                     "Momento mínimo E.060 10.12.3.2" if str(value).startswith("hipótesis") else value)
        fields.append({"Parametro": labels.get(field, field), "Valor": display(value, field)})
    return fields


def location_caption(item):
    source = item["Source"]
    metadata = [("Piso", item["Story"]), ("Columna", item["Unique_Name"]),
                ("Caso", source.get("Output_Case", source.get("Load_Case", source.get("Selected_Case")))),
                ("Estación [m]", source.get("Station")), ("Eje", source.get("Direction")),
                ("Paso", source.get("Step_Type")), ("Índice de paso", source.get("Step_Number"))]
    return "; ".join(f"{name}: {display(value, 'Station') if name == 'Estación [m]' else value}"
                     for name, value in metadata if value is not None and value != "")
