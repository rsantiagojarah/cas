"""Comandos y cálculos extraídos por responsabilidad; contratos públicos conservados."""

from __future__ import annotations
from axis.cli.muros_common import _project, _sanitize, _to_f
from axis.core.exceptions import InvalidInput
from axis.core.database import read_csv
from axis.engine.engine import run
from axis.core.database import write_results_csv
from axis.cli.muros_single_report import _format_design_output


def handle_muro_diseno(args: list[str]) -> str:
    """cas muro diseno [nombre] [DEFORMACION|ESFUERZO] [R]

    Ejecuta el diseño completo RNE E.060 de un muro almacenado (o todos).
    R = factor de ductilidad E.030 para min(Mn/Mua, R); default 6.
    """
    pp = _project()
    rows = read_csv(pp, "muros")
    if not rows:
        raise InvalidInput("No hay muros almacenados. Use 'cas muro add ...' primero.")

    nombre_filtro = None
    boundary_method = None
    R_val = None
    for a in args:
        au = a.upper()
        if au in ("DEFORMACION", "ESFUERZO"):
            boundary_method = au
        elif nombre_filtro is None:
            nombre_filtro = a
        elif R_val is None:
            try:
                R_val = float(a)
            except ValueError:
                pass

    if nombre_filtro:
        rows = [r for r in rows if r.get("nombre") == nombre_filtro]
        if not rows:
            raise InvalidInput(f"Muro '{nombre_filtro}' no encontrado.")

    all_results: list[dict] = []
    outputs: list[str] = []

    for row in rows:
        nombre = row["nombre"]
        hm = _to_f(row["hm"])
        lm = _to_f(row["lm"])
        t = _to_f(row["t"])
        fc = _to_f(row["fc"])
        fy = _to_f(row["fy"])
        fyt = _to_f(row["fyt"])
        Pu_tn = _to_f(row["Pu"])
        Vu_tn = _to_f(row["Vu"])
        Mu_tnm = _to_f(row["Mu"])
        delta_u = _to_f(row.get("delta_u"))
        c_val = _to_f(row.get("c"))
        Mn_tnm = _to_f(row.get("Mn_manual"))

        # Conversiones: Tn→kg, Tn-m→kg·cm
        Pu_kg = Pu_tn * 1000.0
        Vu_kg = Vu_tn * 1000.0
        Mu_kgcm = Mu_tnm * 100000.0
        Mn_kgcm = Mn_tnm * 100000.0 if Mn_tnm else None

        data = {
            "nombre": nombre,
            "hm": hm,
            "lm": lm,
            "t": t,
            "fc": fc,
            "fy": fy,
            "fyt": fyt,
            "Pu": Pu_kg,
            "Vu": Vu_kg,
            "Mu": Mu_kgcm,
        }
        if delta_u is not None:
            data["delta_u"] = delta_u
        if c_val is not None:
            data["c"] = c_val
        if Mn_kgcm is not None:
            data["Mn_manual"] = Mn_kgcm
        if boundary_method:
            data["boundary_method"] = boundary_method
        R = R_val if R_val is not None else 6.0
        data["R"] = R

        result = run("diseno", "muro", data)
        all_results.append(result)
        outputs.append(_format_design_output(result, Pu_tn, Vu_tn, Mu_tnm))

    # Guardar resultados
    results_dir = pp / "results" / "muros_diseno"
    results_dir.mkdir(parents=True, exist_ok=True)
    for res in all_results:
        fname = _sanitize(res["nombre"]) + ".csv"
        write_results_csv(pp, f"muros_diseno/{fname}", [res])

    return "\n\n".join(outputs) + f"\n\nResultados guardados en: {results_dir}"
