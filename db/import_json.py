"""Перенос JSON: python -m db.import_json --json PATH --database PATH."""

import argparse
from pathlib import Path

from core.storage import load_data
from db.database import (
    BASE_DIR, DEFAULT_DATABASE, get_connection, initialize_database,
)


def import_data(source: Path, database: Path = DEFAULT_DATABASE) -> dict:
    source = Path(source)
    if not source.is_file():
        raise FileNotFoundError(source)
    users, equipment, bookings = load_data(source)
    initialize_database(database)
    with get_connection(database) as conn:
        # Один commit на весь импорт: при ошибке вставки откатятся целиком.
        with conn:
            conn.executemany(
                "INSERT INTO users (id, name, email, is_active) "
                "VALUES (?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
                [(u.id, u.name, u.email, u.is_active) for u in users],
            )
            conn.executemany(
                "INSERT INTO equipment (id, name, hourly_rate, is_working) "
                "VALUES (?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
                [(e.id, e.name, str(e.hourly_rate), e.is_working)
                 for e in equipment],
            )
            conn.executemany(
                "INSERT INTO bookings (id, user_id, equipment_id, start, "
                "end, is_cancelled, hourly_rate) VALUES (?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(id) DO NOTHING",
                [(b.id, b.user.id, b.equipment.id,
                  b.period.start.isoformat(timespec="microseconds"),
                  b.period.end.isoformat(timespec="microseconds"),
                  b.is_cancelled, str(b.hourly_rate)) for b in bookings],
            )
        return {
            "users": conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "equipment": conn.execute(
                "SELECT COUNT(*) FROM equipment"
            ).fetchone()[0],
            "bookings": conn.execute(
                "SELECT COUNT(*) FROM bookings"
            ).fetchone()[0],
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    source = BASE_DIR / "data" / "service.json"
    if not source.exists():
        source = BASE_DIR / "data" / "example.json"
    parser.add_argument("--json", type=Path, default=source)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    args = parser.parse_args()
    try:
        counts = import_data(args.json, args.database)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Ошибка импорта: {exc}\n")
    print(f"База: {args.database}")
    print(counts)


if __name__ == "__main__":
    main()
