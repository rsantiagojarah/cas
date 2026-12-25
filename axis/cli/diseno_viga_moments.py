"""Diseno viga moments: responsabilidad extraída del módulo handlers_diseno."""

from __future__ import annotations
from axis.core.exceptions import NoActiveProject, InvalidInput
from axis.core.project import get_active_project_path
from axis.core.database import read_csv, write_csv
from axis.core.utils import to_float
from axis.cli.tables import format_table
from axis.cli.handlers import get_base_path
from axis.cli.diseno_common import _nombres_momentos_estructurados


def _es_entero_positivo(s: str) -> bool:
    return s.isdigit() and int(s) >= 1


def _filas_momentos_orden_flexion(project_path) -> list[dict]:
    """Lista (viga, nombre, Mu...) en el mismo orden que la tabla de cas flexion viga."""
    viga_rows = read_csv(project_path, "viga")
    momentos = read_csv(project_path, "viga_momentos")
    if not viga_rows or not momentos or "viga" not in (momentos[0] or {}):
        return []
    tiene_col = "viga" in momentos[0]
    una_sola = len(viga_rows) == 1
    out = []
    for beam in viga_rows:
        nom_viga = beam.get("nombre", "")
        for m in momentos:
            if tiene_col and m.get("viga", "") != nom_viga:
                continue
            if not una_sola and not tiene_col:
                continue
            out.append({"viga": nom_viga, "nombre": m.get("nombre", "—")})
    return out


def handle_viga_momento(args: list[str]) -> str:
    """cas viga momento add ... | list | delete <i> | delete <viga> <nombre>"""
    project_path = get_active_project_path(get_base_path())
    if not project_path:
        raise NoActiveProject("No hay proyecto activo. Use 'cas use <proyecto>'.")
    if not args:
        raise InvalidInput("Uso: cas viga momento add [nombre_viga|índice] <nombre> <Mu>  |  Mu1 Mu2...  |  T S M Mu...")
    sub = args[0].lower()
    if sub == "add":
        if len(args) < 3:
            raise InvalidInput("Uso: cas viga momento add [nombre_viga|índice] <nombre> <Mu>  |  Mu1 Mu2...  |  T S M Mu...")
        if len(args) == 3:
            vigas = read_csv(project_path, "viga") or [{}]
            nombre_viga = vigas[0].get("nombre", "") if vigas else ""
            nombre_mom = args[1]
            mu_val = args[2]
            to_float(mu_val)
            rows = read_csv(project_path, "viga_momentos")
            nueva = {"viga": nombre_viga, "nombre": nombre_mom, "Mu": mu_val}
            idx = next((i for i, r in enumerate(rows) if r.get("viga", "") == nombre_viga and r.get("nombre", "") == nombre_mom), None)
            if idx is not None:
                rows[idx] = nueva
            else:
                rows.append(nueva)
            write_csv(project_path, rows, "viga_momentos")
            return f"Momento añadido a '{nombre_viga}': '{nombre_mom}' Mu={mu_val}."
        ident_viga = args[1]
        rest = args[2:]
        vigas = read_csv(project_path, "viga") or []
        if ident_viga.isdigit():
            idx_v = int(ident_viga)
            if idx_v < 1 or idx_v > len(vigas):
                raise InvalidInput(f"Índice {idx_v} inválido. Hay {len(vigas)} viga(s). Use 'cas viga list'.")
            nombre_viga = vigas[idx_v - 1].get("nombre", "")
        else:
            nombre_viga = ident_viga
        try:
            to_float(rest[0])
            primer_es_num = True
        except (ValueError, TypeError, InvalidInput):
            primer_es_num = False
        if not primer_es_num:
            nombre_mom = " ".join(rest[:-1]).strip() or "—"
            mu_val = rest[-1]
            to_float(mu_val)
            rows = read_csv(project_path, "viga_momentos")
            nueva = {"viga": nombre_viga, "nombre": nombre_mom, "Mu": mu_val}
            idx = next((i for i, r in enumerate(rows) if r.get("viga", "") == nombre_viga and r.get("nombre", "") == nombre_mom), None)
            if idx is not None:
                rows[idx] = nueva
            else:
                rows.append(nueva)
            write_csv(project_path, rows, "viga_momentos")
            return f"Momento añadido a '{nombre_viga}': '{nombre_mom}' Mu={mu_val}."
        if len(rest) >= 4 and _es_entero_positivo(rest[0]) and _es_entero_positivo(rest[1]) and _es_entero_positivo(rest[2]):
            t, s, m = int(rest[0]), int(rest[1]), int(rest[2])
            n = t * s * m
            if len(rest) == 3 + n:
                mu_vals = rest[3 : 3 + n]
                for v in mu_vals:
                    to_float(v)
                nombres = _nombres_momentos_estructurados(t, s, m)
                rows = read_csv(project_path, "viga_momentos")
                for i, nom in enumerate(nombres):
                    nueva = {"viga": nombre_viga, "nombre": nom, "Mu": mu_vals[i]}
                    idx = next((j for j, r in enumerate(rows) if r.get("viga", "") == nombre_viga and r.get("nombre", "") == nom), None)
                    if idx is not None:
                        rows[idx] = nueva
                    else:
                        rows.append(nueva)
                write_csv(project_path, rows, "viga_momentos")
                return f"{n} momento(s) añadido(s) a '{nombre_viga}' (estructura {t}×{s}×{m})."
        nombres = [f"M{i + 1}" for i in range(len(rest))]
        for v in rest:
            to_float(v)
        rows = read_csv(project_path, "viga_momentos")
        for i, mu_val in enumerate(rest):
            nom = nombres[i]
            nueva = {"viga": nombre_viga, "nombre": nom, "Mu": mu_val}
            idx = next((j for j, r in enumerate(rows) if r.get("viga", "") == nombre_viga and r.get("nombre", "") == nom), None)
            if idx is not None:
                rows[idx] = nueva
            else:
                rows.append(nueva)
        write_csv(project_path, rows, "viga_momentos")
        return f"{len(rest)} momento(s) añadido(s) a '{nombre_viga}' (M1, M2, ...)."
    if sub == "list":
        rows = read_csv(project_path, "viga_momentos")
        if not rows:
            return "No hay momentos. Use: cas viga momento add [viga|i] <nombre> <Mu>  |  Mu1 Mu2...  |  T S M Mu..."
        filtro = args[1] if len(args) > 1 else None
        if filtro and "viga" in rows[0]:
            rows = [r for r in rows if r.get("viga") == filtro]
        if not rows:
            return f"No hay momentos para la viga '{filtro}'."
        for i, r in enumerate(rows):
            r["N"] = str(i + 1)
        cols = ["N", "viga", "nombre", "Mu"] if rows and "viga" in rows[0] else ["N", "nombre", "Mu"]
        return "Momentos\n\n" + format_table(rows, columns=cols)
    if sub == "delete":
        if len(args) < 2:
            raise InvalidInput("Uso: cas viga momento delete <nº fila>  |  delete <viga> <nombre>")
        rows = read_csv(project_path, "viga_momentos")
        if len(args) >= 3 and "viga" in (rows[0] if rows else {}):
            nombre_viga_del = args[1]
            nombre_mom_del = " ".join(args[2:]).strip()
            idx = next(
                (i for i, r in enumerate(rows) if r.get("viga", "") == nombre_viga_del and r.get("nombre", "") == nombre_mom_del), None
            )
            if idx is None:
                raise InvalidInput(f"No hay momento '{nombre_mom_del}' en la viga '{nombre_viga_del}'.")
            rows.pop(idx)
            write_csv(project_path, rows, "viga_momentos")
            return f"Momento '{nombre_mom_del}' de la viga '{nombre_viga_del}' eliminado."
        try:
            idx = int(args[1])
        except ValueError:
            raise InvalidInput("El índice debe ser un número (nº de fila en 'cas flexion viga'), o use: delete <viga> <nombre>")
        orden_flexion = _filas_momentos_orden_flexion(project_path)
        if orden_flexion:
            if idx < 1 or idx > len(orden_flexion):
                raise InvalidInput(f"Fila {idx} inválida. Hay {len(orden_flexion)} filas (mismo orden que 'cas flexion viga').")
            viga_nom = orden_flexion[idx - 1]["viga"]
            mom_nom = orden_flexion[idx - 1]["nombre"]
            pos = next((i for i, r in enumerate(rows) if r.get("viga", "") == viga_nom and r.get("nombre", "") == mom_nom), None)
            if pos is not None:
                rows.pop(pos)
                write_csv(project_path, rows, "viga_momentos")
            return f"Momento fila {idx} ('{mom_nom}' de '{viga_nom}') eliminado."
        if idx < 1 or idx > len(rows):
            raise InvalidInput(f"Índice {idx} inválido. Hay {len(rows)} momento(s).")
        rows.pop(idx - 1)
        write_csv(project_path, rows, "viga_momentos")
        return f"Momento {idx} eliminado."
    raise InvalidInput("Uso: cas viga momento add ...  |  list  |  delete <i>  |  delete <viga> <nombre>")
