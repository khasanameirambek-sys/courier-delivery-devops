"""Деректер қорымен жұмыс.

Өндірісте (контейнерде) PostgreSQL қолданылады, DATABASE_URL арқылы беріледі.
Тесттерде DATABASE_URL=sqlite:///... арқылы SQLite қолданылады.
"""
import os
import sqlite3

from flask import current_app, g

SCHEMA_SQLITE = """
CREATE TABLE IF NOT EXISTS couriers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    phone TEXT NOT NULL UNIQUE,
    transport TEXT NOT NULL DEFAULT 'bike',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_name TEXT NOT NULL,
    customer_phone TEXT NOT NULL,
    pickup_address TEXT NOT NULL,
    delivery_address TEXT NOT NULL,
    weight_kg REAL NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'created',
    courier_id INTEGER REFERENCES couriers(id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS status_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id),
    old_status TEXT,
    new_status TEXT NOT NULL,
    comment TEXT,
    changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


def _is_postgres(url: str) -> bool:
    return url.startswith("postgres")


def _connect(url: str):
    if _is_postgres(url):
        import psycopg2
        import psycopg2.extras

        conn = psycopg2.connect(url, cursor_factory=psycopg2.extras.RealDictCursor)
        conn.autocommit = False
        return conn
    path = url.replace("sqlite:///", "", 1)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db():
    if "db" not in g:
        g.db = _connect(current_app.config["DATABASE_URL"])
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def _sql(query: str) -> str:
    """SQLite '?' белгілерін PostgreSQL '%s' белгілеріне ауыстырады."""
    if _is_postgres(current_app.config["DATABASE_URL"]):
        return query.replace("?", "%s")
    return query


def query(sql: str, params=(), one=False):
    conn = get_db()
    cur = conn.cursor()
    cur.execute(_sql(sql), params)
    rows = [dict(r) for r in cur.fetchall()]
    cur.close()
    return (rows[0] if rows else None) if one else rows


def execute(sql: str, params=(), returning=False):
    """INSERT/UPDATE орындайды. returning=True болса, жаңа жолдың id мәнін қайтарады."""
    conn = get_db()
    cur = conn.cursor()
    if returning and _is_postgres(current_app.config["DATABASE_URL"]):
        cur.execute(_sql(sql) + " RETURNING id", params)
        new_id = cur.fetchone()["id"]
    else:
        cur.execute(_sql(sql), params)
        new_id = cur.lastrowid
    cur.close()
    return new_id


def commit():
    get_db().commit()


def rollback():
    get_db().rollback()


def init_sqlite(url: str) -> None:
    """Тесттер үшін SQLite сызбасын жасайды (PostgreSQL сызбасы db/init.sql ішінде)."""
    if _is_postgres(url):
        return
    conn = _connect(url)
    conn.executescript(SCHEMA_SQLITE)
    conn.commit()
    conn.close()


def ping() -> bool:
    try:
        query("SELECT 1 AS ok", one=True)
        return True
    except Exception:  # noqa: BLE001
        return False


def database_url_from_env() -> str:
    url = os.getenv("DATABASE_URL")
    if url:
        return url
    user = os.getenv("POSTGRES_USER", "courier")
    password = os.getenv("POSTGRES_PASSWORD", "")
    host = os.getenv("POSTGRES_HOST", "db")
    port = os.getenv("POSTGRES_PORT", "5432")
    name = os.getenv("POSTGRES_DB", "courier_db")
    return f"postgresql://{user}:{password}@{host}:{port}/{name}"
