"""Data access layer: the only module that talks to SQLite."""

import sqlite3
from contextlib import closing

from ..models import Item

_SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE,
    description TEXT
)
"""


class ItemRepository:
    """Stores and loads items using the standard library sqlite3 module."""

    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        with closing(self._connect()) as conn, conn:
            conn.execute(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def list_all(self) -> list[Item]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT id, name, description FROM items ORDER BY id"
            ).fetchall()
        return [Item(**dict(row)) for row in rows]

    def get_by_name(self, name: str) -> Item | None:
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT id, name, description FROM items WHERE name = ?", (name,)
            ).fetchone()
        return Item(**dict(row)) if row else None

    def add(self, name: str, description: str | None) -> Item:
        with closing(self._connect()) as conn, conn:
            cursor = conn.execute(
                "INSERT INTO items (name, description) VALUES (?, ?)",
                (name, description),
            )
            new_id = cursor.lastrowid
        return Item(id=new_id, name=name, description=description)
