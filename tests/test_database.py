import json
import sqlite3

import pytest

from db.database import BASE_DIR, get_connection, initialize_database
from db.import_json import import_data


def test_import_preserves_ids_relations_rates_and_is_repeatable(tmp_path):
    database = tmp_path / "service.sqlite3"
    source = BASE_DIR / "data" / "example.json"
    first = import_data(source, database)
    assert import_data(source, database) == first
    assert first == {"users": 2, "equipment": 3, "bookings": 1}
    with get_connection(database) as conn:
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        booking = conn.execute("SELECT * FROM bookings").fetchone()
        assert booking["hourly_rate"] == "250.00"
        assert booking["equipment_id"] == 1
        assert booking["user_id"] == 1
        conn.execute("UPDATE equipment SET hourly_rate = '999.00'")
        conn.commit()
    # Повторный импорт не перезаписывает существующие данные.
    import_data(source, database)
    with get_connection(database) as conn:
        assert conn.execute(
            "SELECT hourly_rate FROM equipment WHERE id = 1"
        ).fetchone()[0] == "999.00"
        assert conn.execute(
            "SELECT hourly_rate FROM bookings WHERE id = 1"
        ).fetchone()[0] == "250.00"


def test_foreign_keys_and_period_constraint(tmp_path):
    database = tmp_path / "service.sqlite3"
    initialize_database(database)
    with get_connection(database) as conn:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO bookings VALUES (1, 9, 9, ?, ?, 0, '100')",
                ("2026-10-15T09:00:00", "2026-10-15T10:00:00"),
            )
        conn.execute("INSERT INTO users VALUES (1, 'A', 'a@b.c', 1)")
        conn.execute("INSERT INTO equipment VALUES (1, 'A', '100', 1)")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO bookings VALUES (1, 1, 1, ?, ?, 0, '100')",
                ("2026-10-15T10:00:00", "2026-10-15T09:00:00"),
            )


def test_invalid_json_does_not_create_database(tmp_path):
    source = tmp_path / "invalid.json"
    source.write_text(json.dumps({"users": []}), encoding="utf-8")
    database = tmp_path / "service.sqlite3"
    with pytest.raises(ValueError):
        import_data(source, database)
    assert not database.exists()


def test_missing_database_is_not_silently_created(tmp_path):
    database = tmp_path / "missing.sqlite3"
    with pytest.raises(FileNotFoundError):
        with get_connection(database):
            pass
    assert not database.exists()


def test_connection_is_closed_after_use(tmp_path):
    database = tmp_path / "service.sqlite3"
    initialize_database(database)
    with get_connection(database) as conn:
        conn.execute("SELECT 1")
    with pytest.raises(sqlite3.ProgrammingError):
        conn.execute("SELECT 1")
