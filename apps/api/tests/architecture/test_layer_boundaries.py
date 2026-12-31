"""Layer boundary and architectural coupling tests for apps/api/src.

Enforces:
- Unidirectional layering: models -> schemas -> services -> routers
- Services do not import FastAPI HTTP transport symbols
- Models and schemas do not import routers or services
- Routers do not import raw SQLAlchemy engine
- Zero circular module dependencies in src/
"""
import ast
from collections import defaultdict
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[2] / "src"


def _parse_python_files(directory: Path):
    for path in directory.rglob("*.py"):
        yield path, ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def test_services_do_not_import_fastapi_transport():
    forbidden = {"APIRouter", "Request", "Response", "HTTPException"}
    violations = []
    for path, tree in _parse_python_files(SRC_DIR / "services"):
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == "fastapi":
                for alias in node.names:
                    if alias.name in forbidden:
                        violations.append(f"{path.name} imports {alias.name} from fastapi")
    assert not violations, "Services must stay decoupled from HTTP transport:\n" + "\n".join(violations)


def test_models_and_schemas_do_not_import_routers_or_services():
    violations = []
    for folder in ("models", "schemas"):
        for path, tree in _parse_python_files(SRC_DIR / folder):
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if "src.routers" in alias.name or "src.services" in alias.name:
                            violations.append(f"{folder}/{path.name} imports {alias.name}")
                elif isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    if "routers" in mod or "services" in mod:
                        violations.append(f"{folder}/{path.name} imports from {mod}")
    assert not violations, "Domain layer imports upper layers:\n" + "\n".join(violations)


def test_routers_do_not_import_raw_engine():
    violations = []
    for path, tree in _parse_python_files(SRC_DIR / "routers"):
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and "db" in (node.module or ""):
                for alias in node.names:
                    if alias.name in ("create_engine", "engine"):
                        violations.append(f"{path.name} imports {alias.name} from {node.module}")
    assert not violations, "Routers must use Depends(get_db):\n" + "\n".join(violations)


def test_no_circular_dependencies():
    module_files = {}
    for path, _ in _parse_python_files(SRC_DIR):
        rel = path.relative_to(SRC_DIR.parent).as_posix()
        module_files[rel.replace("/", ".")[:-3]] = path

    graph: dict[str, set[str]] = defaultdict(set)
    for mod_name, path in module_files.items():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name in module_files:
                        graph[mod_name].add(alias.name)
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module in module_files:
                    graph[mod_name].add(node.module)
                for alias in node.names:
                    candidate = f"{node.module}.{alias.name}"
                    if candidate in module_files:
                        graph[mod_name].add(candidate)

    visited: dict[str, int] = {}
    cycles: list[list[str]] = []

    def dfs(node: str, stack: list[str]) -> None:
        visited[node] = 1
        stack.append(node)
        for neighbor in graph.get(node, ()):
            if visited.get(neighbor) == 1:
                idx = stack.index(neighbor)
                cycles.append(stack[idx:] + [neighbor])
            elif neighbor not in visited:
                dfs(neighbor, stack)
        visited[node] = 2
        stack.pop()

    for node in list(module_files.keys()):
        if node not in visited:
            dfs(node, [])

    assert not cycles, "Circular dependencies detected:\n" + "\n".join(" -> ".join(c) for c in cycles)
