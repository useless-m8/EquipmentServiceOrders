PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY CHECK (id > 0),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    email TEXT NOT NULL CHECK (instr(email, '@') > 0),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);

CREATE TABLE IF NOT EXISTS equipment (
    id INTEGER PRIMARY KEY CHECK (id > 0),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    hourly_rate TEXT NOT NULL CHECK (CAST(hourly_rate AS REAL) >= 0),
    is_working INTEGER NOT NULL DEFAULT 1 CHECK (is_working IN (0, 1))
);

CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY CHECK (id > 0),
    user_id INTEGER NOT NULL REFERENCES users(id),
    equipment_id INTEGER NOT NULL REFERENCES equipment(id),
    start TEXT NOT NULL CHECK (julianday(start) IS NOT NULL),
    end TEXT NOT NULL CHECK (julianday(end) IS NOT NULL),
    is_cancelled INTEGER NOT NULL DEFAULT 0 CHECK (is_cancelled IN (0, 1)),
    hourly_rate TEXT NOT NULL CHECK (CAST(hourly_rate AS REAL) >= 0),
    CHECK (julianday(end) > julianday(start))
);

CREATE INDEX IF NOT EXISTS bookings_equipment_period
ON bookings(equipment_id, is_cancelled, start, end);
CREATE INDEX IF NOT EXISTS bookings_user ON bookings(user_id);
