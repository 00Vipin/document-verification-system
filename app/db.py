"""SQLite connection handling."""
import sqlite3
from pathlib import Path

from flask import Flask, current_app, g


def get_db() -> sqlite3.Connection:
    """Return one connection per request."""
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_error=None) -> None:
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db() -> None:
    """Create tables and default categories (safe to run repeatedly)."""
    schema = (Path(__file__).parent / "schema.sql").read_text()
    get_db().executescript(schema)
    get_db().commit()


def init_app(app: Flask) -> None:
    app.teardown_appcontext(close_db)
