"""Database and SQLAlchemy model convention tests."""
import ast
import re
from pathlib import Path

from src.db.base import Base

MODELS_DIR = Path(__file__).resolve().parents[2] / "src" / "models"


def test_all_registered_models_have_primary_keys():
    assert len(Base.metadata.tables) > 0, "No tables registered in Base.metadata"
    missing = [name for name, tbl in Base.metadata.tables.items() if len(tbl.primary_key.columns) == 0]
    assert not missing, f"Tables missing primary keys: {missing}"


def test_table_names_are_snake_case():
    pattern = re.compile(r"^[a-z][a-z0-9_]*$")
    invalid = [name for name in Base.metadata.tables if not pattern.match(name)]
    assert not invalid, f"Tables not following snake_case: {invalid}"


def test_model_classes_declare_tablename():
    violations = []
    for path in MODELS_DIR.glob("*.py"):
        if path.name == "__init__.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                bases = [b.id if isinstance(b, ast.Name) else getattr(b, "attr", "") for b in node.bases]
                if "Base" in bases:
                    has_tablename = any(
                        isinstance(n, ast.Assign)
                        and any(getattr(t, "id", "") == "__tablename__" for t in n.targets)
                        for n in node.body
                    )
                    if not has_tablename:
                        violations.append(f"{path.name}:{node.name} lacks __tablename__")
    assert not violations, "Models missing __tablename__:\n" + "\n".join(violations)
