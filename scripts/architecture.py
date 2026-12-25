"""Control ejecutable de arquitectura, sintaxis, tamaño y excepciones justificadas."""

from __future__ import annotations

import ast
import json
from pathlib import Path
from scripts.dependencies import cycles, graph_errors


def own_sources(root):
    for folder in ("axis", "tests", "scripts"):
        yield from sorted((root / folder).rglob("*.py"))
    if (root / "main.py").exists():
        yield root / "main.py"


def justified(entry):
    return all(isinstance(entry.get(key), str) and len(entry[key].strip()) >= 20 for key in ("reason", "alternative"))


def check(root):
    root = Path(root).resolve()
    errors, trees, sizes = [], {}, {}
    try:
        exceptions = json.loads((root / "docs/architecture-exceptions.json").read_text(encoding="utf-8"))
        if not isinstance(exceptions, dict) or set(exceptions) != {"line_limits", "dependency_exceptions", "cycle_exceptions"}:
            raise ValueError("Esquema de excepciones inválido")
        if not isinstance(exceptions["line_limits"], dict) or not all(
            isinstance(entry, dict) for entry in exceptions["line_limits"].values()
        ):
            raise ValueError("line_limits debe contener rutas y objetos de justificación")
        for key in ("dependency_exceptions", "cycle_exceptions"):
            if not isinstance(exceptions[key], list) or not all(isinstance(entry, dict) for entry in exceptions[key]):
                raise ValueError(f"{key} debe ser una lista de justificaciones")
    except (OSError, ValueError) as exc:
        return [f"Excepciones: {exc}"]
    limits = exceptions["line_limits"]
    for path in own_sources(root):
        relative = path.relative_to(root).as_posix()
        source = path.read_text(encoding="utf-8-sig")
        lines = source.splitlines()
        sizes[relative] = len(lines)
        limit = limits.get(relative, {}).get("max_lines", 250)
        if type(limit) is not int:
            limit = 250
        if len(lines) > limit:
            errors.append(f"{relative}: {len(lines)} líneas; máximo {limit}")
        for number, line in enumerate(lines, 1):
            if len(line) > 150:
                errors.append(f"{relative}:{number}: {len(line)} caracteres; máximo 150")
        try:
            trees[path] = ast.parse(source, filename=relative)
        except SyntaxError as exc:
            errors.append(f"{relative}:{exc.lineno}: {exc.msg}")
    for path, entry in limits.items():
        if path not in sizes or not justified(entry) or type(entry.get("max_lines")) is not int:
            errors.append(f"Excepción de tamaño incompleta o ruta inexistente: {path}")
        elif sizes[path] <= 250 or entry["max_lines"] <= 250:
            errors.append(f"Excepción de tamaño innecesaria: {path}")
    graph, violations = graph_errors(trees, root)
    exempt = set()
    for entry in exceptions["dependency_exceptions"]:
        pair = (entry.get("source"), entry.get("target"))
        if not all(isinstance(name, str) for name in pair):
            errors.append("Excepción de dependencia incompleta: source y target deben ser módulos")
            continue
        if pair not in violations or not justified(entry):
            errors.append(f"Excepción de dependencia incompleta o innecesaria: {pair}")
        exempt.add(pair)
    errors.extend(f"Dependencia prohibida: {a} -> {b}" for a, b in sorted(violations - exempt))
    detected, exempt_cycles = cycles(graph), set()
    for entry in exceptions["cycle_exceptions"]:
        members = entry.get("modules", [])
        if not isinstance(members, list) or not all(isinstance(name, str) for name in members):
            errors.append("Excepción de ciclo incompleta: modules debe ser una lista de módulos")
            continue
        group = tuple(sorted(members))
        if group not in detected or not justified(entry):
            errors.append(f"Excepción de ciclo incompleta o innecesaria: {group}")
        exempt_cycles.add(group)
    errors.extend("Ciclo: " + " -> ".join(group) for group in sorted(detected - exempt_cycles))
    return errors


if __name__ == "__main__":
    issues = check(Path(__file__).resolve().parents[1])
    print("\n".join(issues) if issues else "Arquitectura: correcta")
    raise SystemExit(bool(issues))
