"""Read-only access to the supplied SQLite dataset."""
import sqlite3
from app.config import DATABASE_PATH


def connect():
    if not DATABASE_PATH.is_file():
        raise FileNotFoundError(f"SQLite database not found: {DATABASE_PATH}")
    uri = DATABASE_PATH.resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    return conn


def init_db():
    """Retained as a compatibility guard; schema changes must be explicit migrations."""
    raise RuntimeError("Automatic database initialization is disabled to protect the supplied dataset.")
