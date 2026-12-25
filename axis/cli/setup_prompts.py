"""Preguntas de terminal con validación y cancelación, sin adaptadores ni cálculos."""

import math


class SetupCancelled(Exception):
    """El usuario cancela antes de persistir cambios."""


class SetupPrompt:
    def __init__(self, read=None, write=None):
        self.read = read or input
        self.write = write or print

    def text(self, label, default=None):
        suffix = f" [{default}]" if default is not None else ""
        answer = self.read(f"{label}{suffix}: ").strip()
        if answer.casefold() in {"/cancelar", "/salir"}:
            raise SetupCancelled()
        return answer or (str(default) if default is not None else "")

    def required(self, label, default=None):
        while True:
            value = self.text(label, default)
            if value:
                return value
            self.write("Este dato es obligatorio; /cancelar termina sin guardar.")

    def number(self, label, default=None, minimum=None, *, positive=False):
        while True:
            try:
                number = float(self.text(label, default).replace(",", "."))
                if math.isfinite(number) and (minimum is None or number >= minimum) and (not positive or number > 0):
                    return number
            except ValueError:
                pass
            self.write("Ingrese un número finito dentro del rango indicado.")

    def yes(self, label, default=False):
        while True:
            answer = self.text(label + " (s/n)", "s" if default else "n").casefold()
            if answer in {"s", "si", "sí", "n", "no"}:
                return answer in {"s", "si", "sí"}
            self.write("Responda s o n.")

    def choice(self, label, options, default="1"):
        for key, description in options.items():
            self.write(f"  {key}. {description}")
        while True:
            selected = self.text(label, default)
            if selected in options:
                return selected
            self.write("Seleccione una de las opciones indicadas.")

    def names(self, label, default=None):
        while True:
            values = [value.strip() for value in self.required(label, default).split(",")]
            if all(values) and len(values) == len(set(values)):
                return values
            self.write("Use nombres no vacíos y sin repeticiones, separados por comas.")

    def select(self, label, options, defaults=None, *, empty=False):
        options = list(options)
        for index, value in enumerate(options, 1):
            self.write(f"  {index}. {value}")
        indexes = [str(i) for i, value in enumerate(options, 1) if value in (defaults or [])]
        default = ",".join(indexes) or ("ninguno" if empty else None)
        while True:
            answer = self.text(label + " (números, rangos 1-3 o todos)", default)
            if answer.casefold() == "todos":
                selected = options
            elif answer.casefold() == "ninguno" and empty:
                selected = []
            else:
                try:
                    requested = set()
                    for part in answer.split(","):
                        if part.strip() in options and not part.strip().isdigit():
                            requested.add(options.index(part.strip()))
                        else:
                            limits = [int(v) for v in part.strip().split("-")]
                            first, last = (limits[0], limits[0]) if len(limits) == 1 else limits
                            if not 1 <= first <= last <= len(options):
                                raise ValueError()
                            requested.update(range(first - 1, last))
                    selected = [value for i, value in enumerate(options) if i in requested]
                except (ValueError, IndexError):
                    self.write("Selección inválida; use índices o nombres exactos de la lista.")
                    continue
            if selected or empty:
                return selected
            self.write("Seleccione al menos una opción.")
