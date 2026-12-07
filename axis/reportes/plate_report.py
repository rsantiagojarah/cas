"""Informe consolidado por placa y piso desde resultados ya verificados."""

from pathlib import Path
from docx.shared import Inches
from axis.reportes.plate_word import document, table, number, link
from axis.reportes.plate_figures import figures

NORM_URL = "https://cdn.www.gob.pe/uploads/document/file/2686419/E.060%20Concreto%20Armado%20DS%20N%C2%B0%20010-2009.pdf"


def preliminary(doc, data):
    doc.add_heading("Predimensionamiento de acero en núcleos", 1)
    doc.add_paragraph(
        "Propuesta inicial para dibujar el refuerzo. Usa el momento firmado gobernante por dirección, "
        "su magnitud, la altura restante y fy. No sustituye la verificación biaxial de la sección dibujada."
    )
    rows = data.get("preliminary", {}).get("rows", [])
    table(
        doc,
        ["Placa / piso", "Dir.", "Mu [tf m]", "H [m]", "As por núcleo [cm²]", "Barras propuestas"],
        [
            [f"{r['pier']} / {r['Story']}", r["axis"], r["Mu"], r["H_total"], r["As"], f"{r['bars_per_core']} de {r['diameter_mm']:g} mm"]
            for r in rows
        ],
        [1.8, 0.4, 0.8, 0.6, 1.1, 1.8],
    )
    for error in data.get("preliminary", {}).get("errors", []):
        doc.add_paragraph(f"{error['pier']}: {error['error']}")


def story_report(doc, wall, story):
    doc.add_heading(f"{wall['pier']} — {story['name']}", 2)
    doc.add_paragraph(
        f"Sección {story['section']}. Estado: {story['state']}. Altura {story['height_cm']:g} cm; "
        f"elevación {story['elevation_cm']:g} cm."
    )
    if story.get("axes"):
        axes = story["axes"]
        doc.add_paragraph(
            f"Giro {axes.get('rotation_deg')}°; nuevo origen respecto a ETABS: "
            f"d2={axes.get('d2_m')} m, d3={axes.get('d3_m')} m. Confirmado: {axes.get('confirmed')}."
        )
    cases = story.get("cases", [])
    if not cases:
        for item in story.get("checks", []):
            doc.add_paragraph(item.get("note", item["state"]))
        return
    doc.add_heading("Demandas originales ETABS", 3)
    table(
        doc,
        ["ID", "Combinación y paso", "Extremo", "P [tf]", "M2 [tf m]", "M3 [tf m]"],
        [
            [
                i,
                f"{r['raw_force']['Output Case']} {r['raw_force'].get('Step Type','')} {r['raw_force'].get('Step Number','')}",
                r["raw_force"]["Location"],
                r["raw_force"]["P"],
                r["raw_force"]["M2"],
                r["raw_force"]["M3"],
            ]
            for i, r in enumerate(cases, 1)
        ],
        [0.35, 2.2, 0.8, 0.85, 1.15, 1.15],
    )
    doc.add_heading("Interacción y eje neutro", 3)
    table(
        doc,
        ["ID", "V2 [tf]", "V3 [tf]", "T [tf m]"],
        [[i, r["raw_force"]["V2"], r["raw_force"]["V3"], r["raw_force"]["T"]] for i, r in enumerate(cases, 1)],
    )
    table(
        doc,
        ["ID", "Estado", "D/C radial", "c nominal [cm]", "c demanda [cm]", "Normal nominal [°]"],
        [
            [
                i,
                r["state"],
                r.get("radial_ratio"),
                r.get("c_nominal", {}).get("c_cm"),
                r.get("neutral_at_demand", {}).get("c_cm"),
                r.get("c_nominal", {}).get("normal_angle_deg"),
            ]
            for i, r in enumerate(cases, 1)
        ],
        [0.35, 1.1, 0.8, 1.3, 1.3, 1.65],
    )
    doc.add_paragraph(
        "c nominal corresponde al axial aplicado y a la capacidad nominal en la dirección simultánea M2/M3. "
        "c demanda corresponde al equilibrio no lineal de las fuerzas aplicadas, con concreto parabólico de meseta. "
        "Un valor ausente puede indicar deformación uniforme o equilibrio no admisible; no se reemplaza por cero."
    )
    doc.add_heading("Controles y acero adoptado", 3)
    controls = [["Piso", c["name"], c.get("demand"), c.get("capacity"), c["state"]] for c in story.get("checks", [])]
    controls += [
        [i, c["name"] + (f" [{c['unit']}]" if c.get("unit") else ""), c.get("demand"), c.get("capacity"), c["state"]]
        for i, r in enumerate(cases, 1)
        for c in r["checks"]
    ]
    table(doc, ["ID", "Control", "Demanda / adoptado", "Capacidad / requerido", "Estado"], controls, [0.4, 2.3, 1.1, 1.2, 1.5])
    notes = sorted({c["note"] for r in cases for c in r["checks"] if c.get("note")})
    notes += sorted({r.get("neutral_at_demand", {}).get("reason", "") for r in cases} - {""})
    for note in notes:
        doc.add_paragraph(note)
    adopted = [
        [i, w["axis"], w["rho_h_adopted"], w["rho_h_required"], w["rho_v_adopted"], w["rho_v_required"]]
        for i, r in enumerate(cases, 1)
        for w in r.get("webs", [])
    ]
    if adopted:
        table(doc, ["ID", "Dir.", "rho h adopt.", "rho h req.", "rho v adopt.", "rho v req."], adopted)


def create_plate_report(data, output):
    output = Path(output)
    doc = document(data["title"])
    doc.add_paragraph(f"Estado de la corrida: {data['state']}. Fecha UTC: {data['created_utc']}.")
    doc.add_paragraph(data["conventions"])
    doc.add_paragraph(data["method"])
    doc.add_paragraph(
        "El acero adoptado proviene de los círculos CAD y de las especificaciones horizontales declaradas. "
        "El cálculo no añade barras ni modifica el modelo. La ausencia de datos deja el control SIN VERIFICAR."
    )
    source = data["source"]
    doc.add_heading("Datos de origen", 1)
    doc.add_paragraph(
        f"Fuente: {source.get('path',source.get('model',source['kind']))}. "
        f"Unidades originales: {source['original_units']}. Captura: {source['captured_utc']}."
    )
    if source.get("file_sha256"):
        doc.add_paragraph(f"SHA-256 fuerzas: {source['file_sha256']}")
    doc.add_paragraph("Combinaciones: " + ", ".join(data["config"]["combinations"]))
    preliminary(doc, data)
    if data["stage"] == "verify":
        if data.get("unmapped_piers"):
            doc.add_paragraph("Placas de la fuente sin asignación CAD: " + ", ".join(data["unmapped_piers"]))
        doc.add_heading("Resultados por placa y piso", 1)
        table(
            doc,
            ["Placa", "Piso", "Sección", "Estado"],
            [[w["pier"], s["name"], s["section"], s["state"]] for w in data["walls"] for s in w["stories"]],
            [1.4, 1.5, 1.6, 2.0],
        )
        for wall in data["walls"]:
            for note in wall.get("diagnostics", []):
                doc.add_paragraph(f"{wall['pier']}: {note}")
            for story in wall["stories"]:
                story_report(doc, wall, story)
        plots = figures(data, output)
        doc.add_heading("Secciones CAD y diagramas de interacción", 1)
        for name, section in data["sections"].items():
            doc.add_heading(name, 2)
            if "error" in section:
                doc.add_paragraph(section["error"])
                continue
            definition, cad = section["definition"], section["cad"]
            doc.add_paragraph(
                f"f'c={definition['fc']:g} kgf/cm²; fy={definition['fy']:g} kgf/cm²; "
                f"Ag={cad['area_cm2']:.3f} cm²; As={cad['steel_cm2']:.3f} cm²; {len(definition['bars'])} barras."
            )
            doc.add_paragraph(f"CAD: {cad['path']}. Hash del snapshot: {cad['snapshot_sha256']}.")
            for path in plots[name]:
                doc.add_picture(str(path), width=Inches(6.4))
    doc.add_heading("Criterios y trazabilidad", 1)
    doc.add_paragraph(
        "Interacción: epsilon_cu=0.003; beta1 interpolado en MPa; acero elástico perfectamente plástico; "
        "concreto en tracción despreciado. Se descuenta el concreto ocupado por cada barra. "
        "Phi se obtiene de E.060 9.3.2.2 y el límite axial con estribos de 10.3.6.2. "
        "La superficie muestreada y la consulta de capacidad compatible se contrastan antes de aprobar PMM."
    )
    doc.add_paragraph(
        "El método de demanda usa integración numérica de fibras con una ley parabólica de meseta; "
        "su c no se usa para sustituir el c nominal de los controles de borde. "
        "El tamaño de fibra y las discretizaciones angulares/axiales están en la configuración guardada."
    )
    doc.add_paragraph(
        "Los controles de corte usan almas efectivas explícitas y la geometría real se usa en PMM y esfuerzos. "
        "Confinamiento detallado, anclajes, empalmes y torsión permanecen pendientes cuando corresponden. "
        "Las fuerzas deben incorporar los efectos de segundo orden definidos en el análisis estructural."
    )
    doc.add_paragraph(
        "Archivo maestro: results.json. Anexos digitales: fuerzas, controles, ejes neutros y curvas nominales/de diseño en CSV. "
        "Regenerar este documento consume esos resultados y no vuelve a leer ETABS ni CAD."
    )
    link(doc.add_paragraph(), "RNE E.060, Decreto Supremo 010-2009-VIVIENDA, capítulos 9, 10, 11 y 21", NORM_URL)
    path = output / "reporte_placas.docx"
    doc.save(path)
    return path
