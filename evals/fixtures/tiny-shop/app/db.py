"""SQLite connection and schema. The database path comes from config/settings.yaml."""

import sqlite3
from dataclasses import dataclass
from pathlib import Path

import yaml

SETTINGS = Path(__file__).resolve().parent.parent / "config" / "settings.yaml"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY, username TEXT UNIQUE, salt BLOB, password_hash BLOB
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY, user_id INTEGER, items TEXT, discount_code TEXT
);
"""


@dataclass
class User:
    id: int
    username: str
    salt: bytes
    password_hash: bytes


def connect() -> sqlite3.Connection:
    settings = yaml.safe_load(SETTINGS.read_text())
    connection = sqlite3.connect(settings["database"]["path"], check_same_thread=False)
    connection.executescript(SCHEMA)
    return connection


def find_user(connection: sqlite3.Connection, username: str) -> User | None:
    row = connection.execute(
        "SELECT id, username, salt, password_hash FROM users WHERE username = ?", (username,)
    ).fetchone()
    return User(*row) if row else None
