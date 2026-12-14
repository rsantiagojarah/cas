"""Descripción estructurada del método persistido: prosa, ecuaciones y unidades."""
from axis.reportes.column_formula_symbols import entries


def method_sections(catalog):
    if {item["algorithm"] for item in catalog} != {"whitney-e060-v2"}:
        return [dict(text="Resistencias nominales y de diseño procedentes de las superficies asignadas.", equations=[], symbols=[])]
    return [
        dict(text="Compatibilidad de deformaciones con secciones planas. El concreto a tracción no contribuye a la resistencia.",
             equations=["εcu=0.003"], symbols=entries("ε_{cu}")),
        dict(text="Bloque equivalente de Whitney. El coeficiente β₁ vale 0,85 hasta 28 MPa y disminuye linealmente a 0,65 a 56 MPa.",
             equations=["σc=0.85·f’c", "a=β1·c"], symbols=entries("σ_c", "f’_c", "a", "β_1", "c")),
        dict(text="Acero elastoplástico limitado por la fluencia. Se descuenta el concreto desplazado por las barras.",
             equations=["fs=max[−fy,min(Es·εs,fy)]"], symbols=entries("f_s", "E_s", "ε_s", "f_y")),
        dict(text="Resultantes de la sección, referidas al centroide de concreto.",
             equations=["P=−ΣF/1000", "M2=−Σ(F·y)/100000", "M3=Σ(F·x)/100000"],
             symbols=[("P", "resultante axial de la sección, negativa en compresión [tf]"),
                      *entries("M_2", "M_3", "F", "x", "y")]),
        dict(text="Reducción de resistencia para secciones con estribos, E.060, art. 9.3.2.2. En tracción:",
             equations=["φ=0.90"], symbols=entries("φ")),
        dict(text="Para compresión nominal positiva, con las fuerzas expresadas en kgf:",
             equations=["L=min(0.1·f’c·Ag,0.70·Pb)", "φ=max[0.70,0.90/(1+0.20·Pn/L)]", "0.70≤φ≤0.90"],
             symbols=entries("φ", "P_n", "P_b", "L", "f’_c", "A_g")),
        dict(text="Resistencia nominal de compresión pura y límite axial de diseño, expresados en tf:",
             equations=["P0=(0.85·f’c·(Ag−As)+fy·As)/1000", "Nmax=0.80·0.70·P0"],
             symbols=[*entries("P_0", "f’_c", "A_g", "A_s", "f_y"),
                      ("N_{max,d}", "compresión máxima de diseño de la superficie [tf]")]),
        dict(text="La superficie y cada consulta de capacidad se contrastan con compatibilidad de deformaciones; "
                  "se presentan los errores estimados.", equations=[], symbols=[]),
    ]


def method_paragraphs(catalog):
    """Mantiene el contrato textual de la memoria Markdown con una única definición."""
    return [" ".join([item["text"], "; ".join(item["equations"]) ]).strip() for item in method_sections(catalog)]
