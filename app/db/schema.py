"""Database schema creation and migration helpers."""

import sqlite3

from app.db.connection import get_connection

CREATE_INVENTORY_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS inventory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_name TEXT NOT NULL,
    price INTEGER NOT NULL,
    amount TEXT NOT NULL,
    date TEXT NOT NULL
);
"""

CREATE_USAGE_LOG_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS usage_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_name TEXT NOT NULL,
    used_raw TEXT NOT NULL,
    used_value REAL,
    used_unit TEXT,
    used_date TEXT NOT NULL,
    memo TEXT
);
"""

CREATE_MEAL_LOG_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS meal_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    menu_name TEXT NOT NULL,
    eaten_date TEXT NOT NULL,
    memo TEXT
);
"""


def _get_existing_columns(conn: sqlite3.Connection, table_name: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    return {str(row["name"]) for row in rows}


def _ensure_inventory_columns(conn: sqlite3.Connection) -> None:
    existing = _get_existing_columns(conn, "inventory")
    migration_sql: list[str] = []
    if "expiry_date" not in existing:
        migration_sql.append("ALTER TABLE inventory ADD COLUMN expiry_date TEXT")
    if "qty_value" not in existing:
        migration_sql.append("ALTER TABLE inventory ADD COLUMN qty_value REAL")
    if "qty_unit" not in existing:
        migration_sql.append("ALTER TABLE inventory ADD COLUMN qty_unit TEXT")

    for sql in migration_sql:
        conn.execute(sql)


def initialize_database(db_path: str) -> None:
    """Ensure required tables exist before the bot starts handling commands."""
    with get_connection(db_path) as conn:
        conn.execute(CREATE_INVENTORY_TABLE_SQL)
        _ensure_inventory_columns(conn)
        conn.execute(CREATE_USAGE_LOG_TABLE_SQL)
        conn.execute(CREATE_MEAL_LOG_TABLE_SQL)
        conn.commit()
