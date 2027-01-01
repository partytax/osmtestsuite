import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .auth import hash_password


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    is_admin INTEGER NOT NULL DEFAULT 0 CHECK (is_admin IN (0, 1))
);

CREATE TABLE IF NOT EXISTS invites (
    id INTEGER PRIMARY KEY,
    code_hash TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    created_by INTEGER NOT NULL REFERENCES users(id),
    redeemed_at TEXT,
    redeemed_by INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS test_types (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS overpass_endpoints (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    url TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS tests (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    query TEXT NOT NULL,
    desired_result INTEGER NOT NULL CHECK (desired_result >= 0),
    test_type_id INTEGER NOT NULL REFERENCES test_types(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    area_name TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1)),
    run_time_utc TEXT NOT NULL,
    interval_seconds INTEGER NOT NULL CHECK (interval_seconds > 0)
);

CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY,
    completed_at TEXT NOT NULL,
    test_id INTEGER NOT NULL REFERENCES tests(id) ON DELETE CASCADE,
    desired_result INTEGER CHECK (desired_result >= 0),
    actual_result INTEGER,
    result TEXT NOT NULL CHECK (result IN ('Pass', 'Fail', 'Error')),
    error_text TEXT,
    endpoint_id INTEGER REFERENCES overpass_endpoints(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS runs_test_completed
    ON runs(test_id, completed_at DESC, id DESC);
"""


class Database:
    def __init__(self, path, admin_username, admin_password):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.admin_username = admin_username
        self.admin_password = admin_password

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self):
        with self.connect() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(SCHEMA)
            user_columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(users)").fetchall()
            }
            if "is_admin" not in user_columns:
                connection.execute(
                    """
                    ALTER TABLE users ADD COLUMN is_admin INTEGER NOT NULL DEFAULT 0
                    CHECK (is_admin IN (0, 1))
                    """
                )
            run_columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(runs)").fetchall()
            }
            if "desired_result" not in run_columns:
                connection.execute(
                    "ALTER TABLE runs ADD COLUMN desired_result INTEGER "
                    "CHECK (desired_result >= 0)"
                )
            if "actual_result" not in run_columns:
                connection.execute(
                    "ALTER TABLE runs ADD COLUMN actual_result INTEGER"
                )
            connection.execute(
                "INSERT OR IGNORE INTO test_types (name) VALUES ('Count')"
            )
            user = connection.execute(
                "SELECT id FROM users WHERE username = ?", (self.admin_username,)
            ).fetchone()
            if user is None:
                connection.execute(
                    """
                    INSERT INTO users (username, password_hash, is_admin)
                    VALUES (?, ?, 1)
                    """,
                    (self.admin_username, hash_password(self.admin_password)),
                )
            else:
                connection.execute(
                    "UPDATE users SET is_admin = 1 WHERE id = ?", (user["id"],)
                )

    def count_type_id(self):
        with self.connect() as connection:
            return connection.execute(
                "SELECT id FROM test_types WHERE name = 'Count'"
            ).fetchone()["id"]
