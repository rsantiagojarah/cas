"""Un único parser de propiedades, con modos explícitos para las formas ambiguas."""
import math
from axis.core.exceptions import InvalidInput
from axis.columnas.validation import number


def parse_updates(arguments):
    args = list(arguments)
    aliases = {"ix": "Ix", "iy": "Iy", "ag": "Ag", "ec": "Ec", "bd": "Bd"}
    allowed = {"k", "lu", "k2", "k3", "lu2", "lu3", "Ix", "Iy", "Ag", "Ec", "Bd", "fc", "fy", "h2", "h3"}
    try:
        if not args or len(args) % 2:
            raise ValueError("Use pares --parametro valor.")
        values = {}
        for flag, value in zip(args[::2], args[1::2]):
            name = aliases.get(flag[2:], flag[2:]) if flag.startswith("--") else ""
            if name not in allowed or name in values:
                raise ValueError("Propiedad desconocida o repetida: " + flag)
            values[name] = number(value, name, positive=name != "Bd", nonnegative=name == "Bd")
        return values
    except (ValueError, TypeError, OverflowError) as exc:
        raise InvalidInput(str(exc)) from exc


def parse_values(arguments):
    args = list(arguments)
    try:
        mode = None
        for flag, count in (("--una-inercia", 5), ("--dos-inercias", 6)):
            if flag in args:
                if mode is not None:
                    raise ValueError("Seleccione un solo modo de inercias.")
                mode = count
                args.remove(flag)
        if args and args[0].startswith("--"):
            if mode is not None or len(args) % 2:
                raise ValueError("Use pares --parametro valor.")
            values = parse_updates(args)
            if (not {"Ix", "Iy", "Ag", "Bd"} <= set(values) or
                    not ("k" in values or {"k2", "k3"} <= set(values)) or
                    not ("lu" in values or {"lu2", "lu3"} <= set(values))):
                raise ValueError("Declare --k/--lu o --k2 --k3 --lu2 --lu3, más --ix --iy --ag --bd.")
        else:
            if mode is None:
                if len(args) in (6, 7):
                    raise ValueError("Entrada ambigua: indique --dos-inercias o --una-inercia.")
                mode = 5 if len(args) == 5 else 6
            if not mode <= len(args) <= mode + 2:
                raise ValueError("Con una inercia: k lu I Ag Bd [fc fy]; con dos: k lu Ix Iy Ag Bd [fc fy].")
            parsed = [float(value) for value in args]
            if mode == 5:
                k, lu, inertia, area, bd = parsed[:5]
                values = dict(k=k, lu=lu, Ix=inertia, Iy=inertia, Ag=area, Bd=bd)
            else:
                values = dict(zip(("k", "lu", "Ix", "Iy", "Ag", "Bd"), parsed[:6]))
            values.update(dict(zip(("fc", "fy"), parsed[mode:])))
        values.setdefault("fc", 210)
        values.setdefault("fy", 4200)
        for name, value in values.items():
            number(value, name, positive=name != "Bd", nonnegative=name == "Bd")
        values.setdefault("Ec", 15000 * math.sqrt(values["fc"]))
        return values
    except (ValueError, TypeError, OverflowError) as exc:
        raise InvalidInput(str(exc)) from exc
