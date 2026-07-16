from __future__ import annotations

import ast
import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
import sqlalchemy as sa
from packaging.requirements import Requirement

BACKEND_ROOT = Path(__file__).parents[2]
MIGRATIONS = BACKEND_ROOT / "alembic" / "versions"
V2_PATH = MIGRATIONS / "202607130001_add_v2_features_tables.py"
REFRESH_PATH = MIGRATIONS / "202607160001_add_refresh_tokens.py"
SESSION_SUMMARY_REPAIR_PATH = (
    MIGRATIONS / "202607160002_repair_session_summary_schema.py"
)
REQUIREMENTS_PATH = BACKEND_ROOT / "requirements.txt"
V2_TABLES = {
    "baseline_profiles",
    "achievement_definitions",
    "user_achievements",
    "reminder_preferences",
    "mood_entries",
    "data_retention",
}


def _load_migration(path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _function_node(path: Path, name: str) -> ast.FunctionDef:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


class RecordingOperations:
    def __init__(self) -> None:
        self.created_tables: list[tuple[str, tuple[object, ...]]] = []
        self.dropped_tables: list[str] = []
        self.executed_sql: list[str] = []
        self.altered_columns: list[tuple[tuple[object, ...], dict[str, object]]] = []

    def get_bind(self) -> object:
        return object()

    def create_table(self, name: str, *elements: object) -> None:
        self.created_tables.append((name, elements))

    def drop_table(self, name: str) -> None:
        self.dropped_tables.append(name)

    def execute(self, statement: object) -> None:
        self.executed_sql.append(str(statement))

    def alter_column(self, *args: object, **kwargs: object) -> None:
        self.altered_columns.append((args, kwargs))


def test_v2_upgrade_contains_no_drop_operation() -> None:
    upgrade = _function_node(V2_PATH, "upgrade")

    drop_calls = [
        node
        for node in ast.walk(upgrade)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "drop_table"
    ]
    drop_sql = [
        node.value
        for node in ast.walk(upgrade)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and "drop" in node.value.lower()
    ]

    assert drop_calls == []
    assert drop_sql == []


def test_v2_skips_tables_already_present_in_partial_database(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    migration = _load_migration(V2_PATH)
    operations = RecordingOperations()

    class Inspector:
        @staticmethod
        def get_table_names() -> list[str]:
            return sorted(V2_TABLES)

    monkeypatch.setattr(migration, "op", operations)
    monkeypatch.setattr(migration.sa, "inspect", lambda bind: Inspector())

    migration.upgrade()

    assert operations.created_tables == []
    assert operations.dropped_tables == []
    assert operations.executed_sql == []


def test_v2_does_not_recreate_or_downgrade_initial_feature_flags() -> None:
    upgrade = ast.unparse(_function_node(V2_PATH, "upgrade"))
    downgrade = ast.unparse(_function_node(V2_PATH, "downgrade"))

    assert "feature_flags" not in upgrade
    assert "feature_flags" not in downgrade


def test_refresh_token_revision_extends_v2_chain() -> None:
    migration = _load_migration(REFRESH_PATH)

    assert migration.revision == "202607160001"
    assert migration.down_revision == "202607130001"


def test_session_summary_repair_extends_refresh_token_chain() -> None:
    migration = _load_migration(SESSION_SUMMARY_REPAIR_PATH)

    assert migration.revision == "202607160002"
    assert migration.down_revision == "202607160001"


def test_refresh_token_upgrade_skips_table_created_by_historical_create_all(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    migration = _load_migration(REFRESH_PATH)
    operations = RecordingOperations()

    class Inspector:
        @staticmethod
        def get_table_names() -> list[str]:
            return ["refresh_tokens"]

    monkeypatch.setattr(migration, "op", operations)
    monkeypatch.setattr(migration.sa, "inspect", lambda bind: Inspector())

    migration.upgrade()

    assert operations.created_tables == []


def test_refresh_token_migration_defines_required_schema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    migration = _load_migration(REFRESH_PATH)
    operations = RecordingOperations()
    monkeypatch.setattr(migration, "op", operations)

    class Inspector:
        @staticmethod
        def get_table_names() -> list[str]:
            return []

    monkeypatch.setattr(migration.sa, "inspect", lambda bind: Inspector())

    migration.upgrade()

    assert len(operations.created_tables) == 1
    table_name, elements = operations.created_tables[0]
    assert table_name == "refresh_tokens"

    columns = {
        element.name: element
        for element in elements
        if isinstance(element, sa.Column)
    }
    assert set(columns) == {
        "id",
        "user_id",
        "jti",
        "hashed_token",
        "expires_at",
        "revoked_at",
        "device_info",
        "created_at",
    }
    assert columns["created_at"].nullable is False
    assert columns["created_at"].server_default is not None

    foreign_keys = [
        element for element in elements if isinstance(element, sa.ForeignKeyConstraint)
    ]
    assert len(foreign_keys) == 1
    assert foreign_keys[0].elements[0]._colspec == "users.id"
    assert foreign_keys[0].ondelete == "CASCADE"

    unique_constraints = [
        element for element in elements if isinstance(element, sa.UniqueConstraint)
    ]
    assert any(tuple(item._pending_colargs) == ("jti",) for item in unique_constraints)

    indexes = [element for element in elements if isinstance(element, sa.Index)]
    indexed_columns = {
        tuple(str(expression) for expression in index.expressions) for index in indexes
    }
    assert ("user_id", "expires_at") in indexed_columns
    assert ("jti", "expires_at") in indexed_columns


def test_refresh_token_downgrade_only_drops_refresh_tokens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    migration = _load_migration(REFRESH_PATH)
    operations = RecordingOperations()
    monkeypatch.setattr(migration, "op", operations)

    migration.downgrade()

    assert operations.dropped_tables == ["refresh_tokens"]


def test_slim_runtime_installs_timezone_database() -> None:
    requirements = {
        Requirement(line.strip()).name.lower()
        for line in REQUIREMENTS_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }

    assert "tzdata" in requirements
