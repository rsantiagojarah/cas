"""Lee factores nativos de diseño sin resolver 'Automático' mediante suposiciones."""
import math
import re

from axis.columnas.validation import number


def api_values(result, label, count=1):
    if not isinstance(result, (tuple, list)) or len(result) < count + 1 or result[-1] != 0:
        raise ValueError(f"No se pudo leer {label} desde ETABS.")
    return result[:-1]


def read_design_factors(sap):
    """LMajor/LMinor son razones sobre la longitud del objeto; Major=3, Minor=2 en CSI."""
    source = {"table": None, "error": "", "records": {}}
    try:
        code = str(api_values(sap.DesignConcrete.GetCode(), "DesignConcrete.GetCode")[0])
        table_name = "Concrete Column Overwrites - " + code
        source["table"] = table_name
        result = sap.DatabaseTables.GetTableForDisplayArray(table_name, GroupName="")
        api_values(result, table_name, 5)
        fields, count, data = list(result[2]), int(result[3]), list(result[4] or [])
        if count <= 0 or not fields or len(data) != count * len(fields):
            raise ValueError("Tabla de factores vacía o incompleta; no se ejecuta diseño de ETABS.")
        keys = [re.sub(r"[\s_]", "", str(field)).casefold() for field in fields]
        if len(keys) != len(set(keys)) or "uniquename" not in keys:
            raise ValueError("Tabla de factores sin identificadores únicos válidos.")
        for index in range(count):
            record = dict(zip(keys, data[index * len(keys):(index + 1) * len(keys)]))
            identity = str(record["uniquename"]).strip().upper()
            source["records"].setdefault(identity, []).append(record)
    except Exception as exc:
        source["error"] = str(exc)
    return source


def frame_length_cm(sap, name, length_cm):
    ends = api_values(sap.FrameObj.GetPoints(name), "FrameObj.GetPoints", 2)
    coordinates = [api_values(sap.PointObj.GetCoordCartesian(point), "PointObj.GetCoordCartesian", 3)[:3] for point in ends[:2]]
    coordinates = [[number(value, "Coordenada") for value in xyz] for xyz in coordinates]
    return number(math.dist(*coordinates) * length_cm, "Longitud del objeto", positive=True)


def factors_for_column(context, name, story, length):
    records = context["records"].get(name.strip().upper(), [])
    records = [row for row in records if not row.get("story") or row["story"] == story]
    if len(records) != 1:
        raise ValueError(context["error"] or "Sin factores únicos para la columna/piso en la tabla nativa.")
    raw, result, reasons = records[0], {}, []
    for axis, suffix in ((2, "minor"), (3, "major")):
        for target, field in ((f"k{axis}", "k" + suffix), (f"lu{axis}", "l" + suffix)):
            try:
                value = number(raw.get(field), field, positive=True)
                result[target] = value if target.startswith("k") else value * number(length, "Longitud del objeto", positive=True)
            except (ValueError, TypeError) as exc:
                result[target] = None
                reasons.append(f"{target}: Automático/no resuelto o ausente ({exc})")
    return result, {"table": context["table"], "raw": raw, "object_length_cm": length, "issues": reasons}
