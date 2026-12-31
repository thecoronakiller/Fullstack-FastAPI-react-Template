"""SWE metrics and governance tests for apps/api.

Enforces:
- File density: Max 15 files per folder.
- File size: Max 800 lines per file.
- Single Responsibility Principle (SRP): Max 80 lines per function/method.
- Class Cohesion: Max 20 methods and 150 lines per class.
"""
import ast
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[2] / "src"


def test_max_files_per_directory():
    violations = []
    for path in SRC_DIR.rglob("*"):
        if path.is_dir() and not path.name.startswith("__"):
            files = [f for f in path.iterdir() if f.is_file() and not f.name.startswith(".")]
            if len(files) > 15:
                rel_path = path.relative_to(SRC_DIR.parent).as_posix()
                violations.append(f"{rel_path}: {len(files)} files (limit is 15)")
    assert not violations, "Folders exceed file density limit:\n" + "\n".join(violations)


def test_max_file_length():
    violations = []
    for path in SRC_DIR.rglob("*.py"):
        lines = len(path.read_text(encoding="utf-8").splitlines())
        if lines > 800:
            rel_path = path.relative_to(SRC_DIR.parent).as_posix()
            violations.append(f"{rel_path}: {lines} lines (limit is 800)")
    assert not violations, "Files exceed 800 line limit:\n" + "\n".join(violations)


def test_max_function_length():
    violations = []
    for path in SRC_DIR.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        rel_path = path.relative_to(SRC_DIR).as_posix()
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                length = (node.end_lineno - node.lineno) if node.end_lineno else 0
                if length > 80:
                    violations.append(f"{rel_path}:{node.name}: {length} lines (limit is 80)")
    assert not violations, "Functions exceed 80 line limit:\n" + "\n".join(violations)


def test_max_methods_and_length_per_class():
    violations = []
    for path in SRC_DIR.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        rel_path = path.relative_to(SRC_DIR).as_posix()
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                methods = [n for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
                if len(methods) > 20:
                    violations.append(f"{rel_path}:{node.name}: {len(methods)} methods (limit is 20)")
                length = (node.end_lineno - node.lineno) if node.end_lineno else 0
                if length > 150:
                    violations.append(f"{rel_path}:{node.name}: {length} lines (limit is 150)")
    assert not violations, "Classes exceed cohesion limits:\n" + "\n".join(violations)
