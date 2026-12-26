"""Grafo de imports estáticos y límites entre responsabilidades; sin importar CAS."""

from __future__ import annotations

import ast
from pathlib import Path


def is_calculation(module):
    area = module.split(".")[1] if "." in module else ""
    name = module.rsplit(".", 1)[-1]
    if area in {"muros", "columnas", "sections", "interaction", "interaction_mesh"}:
        return True
    if area == "operations" and name.endswith("_calculos"):
        return True
    return area == "sismico" and (
        name.startswith(("irregular_", "tables_e030", "etapa1_peligro"))
        or name
        in {
            "cortante_minima",
            "estaticos_calculos",
            "estaticos_combinaciones",
            "espectro_etabs_2026",
            "etapa2_edificio",
            "modal_analisis",
            "irregularidades_e030",
            "irregularidades_e030_2026",
            "irregularidades_verificacion",
            "irregularidades_verificacion_2026",
            "sistema_clasificacion",
            "sistema_fuerzas",
            "site_data_2026",
        }
    )


def module_name(path: Path, root: Path) -> str:
    return ".".join(path.relative_to(root).with_suffix("").parts).removesuffix(".__init__")


def imports(tree, module, package=False):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parts = (module if package else module.rpartition(".")[0]).split(".")
                base = ".".join(parts[: len(parts) - node.level + 1] + ([base] if base else []))
            yield base
            for alias in node.names:
                yield f"{base}.{alias.name}"


def allowed(source, target):
    """Los flujos sísmicos históricos pueden coordinar datos y presentación."""
    area = source.split(".")[1] if "." in source else ""
    dependency = target.split(".")[1] if "." in target else ""
    if is_calculation(source):
        if dependency == "core":
            return target == "axis.core" or target.split(".")[2] in {"contracts", "exceptions", "utils"}
        return is_calculation(target)
    if area == "core":
        return dependency == "core"
    if area == "engine":
        return dependency in {"engine", "core"}
    if area == "presentation":
        return dependency == "presentation"
    if area == "features":
        return target == "axis.features" or target == "axis.core.contracts" or target.startswith("axis.core.contracts.")
    if area in {"data", "application", "reportes", "sismico", "operations"}:
        return dependency != "cli"
    return True


def graph_errors(trees, root):
    modules = {module_name(path, root): (path, tree) for path, tree in trees.items() if path.is_relative_to(root / "axis")}
    graph = {name: set() for name in modules}
    violations = set()
    for module, (path, tree) in modules.items():
        for target in imports(tree, module, path.name == "__init__.py"):
            if target in graph and target != module:
                graph[module].add(target)
            if target.startswith("axis."):
                provider = target
                while provider not in modules and "." in provider:
                    provider = provider.rpartition(".")[0]
                if not allowed(module, provider):
                    violations.add((module, target))
            if is_calculation(module) and target.split(".")[0] in {
                "pathlib",
                "os",
                "csv",
                "json",
                "comtypes",
                "pythoncom",
                "win32com",
                "subprocess",
                "socket",
                "requests",
                "http",
                "urllib",
                "sqlite3",
                "docx",
                "fpdf",
                "matplotlib",
            }:
                violations.add((module, target))
        if is_calculation(module):
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                if isinstance(node.func, ast.Name) and node.func.id == "open":
                    violations.add((module, "open"))
                if isinstance(node.func, ast.Attribute) and node.func.attr in {
                    "read_csv",
                    "to_csv",
                    "read_excel",
                    "to_excel",
                    "read_sql",
                    "write_text",
                    "read_text",
                    "write_bytes",
                    "read_bytes",
                    "savefig",
                }:
                    violations.add((module, node.func.attr))
        if module.endswith("_feature"):
            for node in ast.walk(tree):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    base = node.module if isinstance(node, ast.ImportFrom) else ",".join(a.name for a in node.names)
                    if base not in {"__future__", "axis.core.contracts"}:
                        violations.add((module, base))
    return graph, violations


def cycles(graph):
    """Componentes fuertemente conexas mediante Tarjan, incluyendo ciclos propios."""
    index, low, stack, active, found = {}, {}, [], set(), []

    def visit(node):
        index[node] = low[node] = len(index)
        stack.append(node)
        active.add(node)
        for target in graph[node]:
            if target not in index:
                visit(target)
                low[node] = min(low[node], low[target])
            elif target in active:
                low[node] = min(low[node], index[target])
        if low[node] == index[node]:
            component = []
            while True:
                target = stack.pop()
                active.remove(target)
                component.append(target)
                if target == node:
                    break
            if len(component) > 1 or node in graph[node]:
                found.append(tuple(sorted(component)))

    for node in graph:
        if node not in index:
            visit(node)
    return set(found)
