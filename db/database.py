"""Отдельная база предметной области ПР7, без Django ORM."""

import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DATABASE = BASE_DIR / "data" / "equipment.sqlite3"


def database_path() -> Path:
    from django.conf import settings

    if settings.configured:
        return Path(getattr(settings, "SERVICE_DATABASE_FILE",
                            DEFAULT_DATABASE))
    return DEFAULT_DATABASE


@contextmanager
def get_connection(path: Path | None = None, *, create: bool = False):
    target = Path(path) if path is not None else database_path()
    if create:
        target.parent.mkdir(parents=True, exist_ok=True)
    elif not target.is_file():
        raise FileNotFoundError(
            "База не создана. Выполните python -m db.import_json."
        )
    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    # SQLite lower() по умолчанию не понимает кириллицу.
    conn.create_function("lower", 1, lambda s: s.casefold())
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
    finally:
        conn.close()


def initialize_database(path: Path | None = None) -> None:
    with get_connection(path, create=True) as conn:
        conn.executescript(
            (BASE_DIR / "sql" / "schema.sql").read_text(encoding="utf-8")
        )
        conn.commit()


def load_queries() -> dict[str, str]:
    source = (BASE_DIR / "sql" / "queries.sql").read_text(encoding="utf-8")
    parts = re.split(r"^-- name: (\w+)\s*$", source, flags=re.MULTILINE)
    return dict(zip(parts[1::2], parts[2::2]))


QUERIES = load_queries()


def fetch_all(name: str, parameters: tuple = ()) -> list[sqlite3.Row]:
    with get_connection() as conn:
        return conn.execute(QUERIES[name], parameters).fetchall()


def fetch_one(name: str, parameters: tuple = ()) -> sqlite3.Row | None:
    with get_connection() as conn:
        return conn.execute(QUERIES[name], parameters).fetchone()
