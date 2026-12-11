"""Una sola sintaxis de Bd adoptado/automático y duración de cargas en los comandos de importación."""
from axis.core.exceptions import InvalidInput


def extract_bd_options(arguments):
    remaining, options, forwarded = [], {}, []
    args, index = list(arguments), 0
    flags = {"--bd": "bd", "--fraccion-viva": "live_fraction", "--fraccion-caso": "case_fractions"}
    while index < len(args):
        flag = args[index]
        if flag not in flags:
            remaining.append(flag)
            index += 1
            continue
        if index + 1 >= len(args) or args[index + 1].startswith("--"):
            raise InvalidInput(f"{flag} requiere un valor.")
        name, value = flags[flag], args[index + 1]
        if name in options:
            raise InvalidInput(f"Opción repetida: {flag}")
        if name == "case_fractions":
            fractions = {}
            for item in value.split(",") if value else []:
                if "=" not in item:
                    raise InvalidInput("Use --fraccion-caso CASO=fraccion,OTRO=fraccion.")
                case, portion = item.rsplit("=", 1)
                case = case.strip()
                if not case or case in fractions:
                    raise InvalidInput("Caso vacío o repetido en --fraccion-caso.")
                fractions[case] = portion
            options[name] = fractions
        else:
            options[name] = value
        forwarded.extend((flag, value))
        index += 2
    return remaining, options, forwarded
