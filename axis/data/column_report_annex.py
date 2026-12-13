"""Exportación íntegra CSV/JSON y ZIP con inventario verificable; no modifica resultados."""
import csv
import hashlib
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED


def csv_bytes(rows):
    fields = list(dict.fromkeys(field for row in rows for field in row)) or ["Ref"]
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({field: json.dumps(value, ensure_ascii=False, separators=(",", ":"))
                         if isinstance(value, (dict, list, tuple)) else value for field, value in row.items()})
    return stream.getvalue().encode("utf-8-sig")


def write_column_annex(output, base, data, datasets, source_bytes):
    output = Path(output)
    folder = output / (base + "_anexos")
    folder.mkdir(parents=True, exist_ok=True)
    files = []

    def write(name, content, rows=None):
        path = folder / name
        path.write_bytes(content)
        files.append(dict(file=name, bytes=len(content), rows=rows, sha256=hashlib.sha256(content).hexdigest()))

    write("diseno_completo.json", source_bytes)
    for name, rows in datasets.items():
        filename = re.sub(r"[^a-zA-Z0-9_-]", "_", name) + ".csv"
        write(filename, csv_bytes(rows), len(rows))
    manifest = dict(version=1, state=data.get("state"), inputs_hash=data.get("inputs_hash"),
                    calculation_version=data.get("calculation_version"),
                    source_sha256=hashlib.sha256(source_bytes).hexdigest(), files=files,
                    encoding="UTF-8 BOM en CSV; UTF-8 en JSON", separator=",",
                    units="Resultados: fuerzas tf, momentos tf·m; propiedades kgf/cm², cm, cm², cm⁴; delta Pu/Pc en kgf.",
                    references="Ref identifica una fila original. Parent_Ref enlaza términos Bd y las hipótesis P-M con su resultado.",
                    completeness="La instantánea JSON conserva todas las entradas, resultados, geometrías, curvas y controles guardados.")
    content = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    (folder / "manifest.json").write_bytes(content)
    archive = output / (base + "_anexos.zip")
    with ZipFile(archive, "w", ZIP_DEFLATED) as bundle:
        for name in [*(record["file"] for record in files), "manifest.json"]:
            bundle.write(folder / name, arcname=folder.name + "/" + name)
    return dict(folder=str(folder), zip=str(archive), files=files,
                links=[("Anexo 1. Resultados detallados de cálculo", archive.name),
                       ("Anexo 2. Registro documental del cálculo", folder.name + "/manifest.json"),
                       ("Anexo 3. Modelo de resultados", folder.name + "/diseno_completo.json")])
