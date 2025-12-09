# app/db_migrations.py
import sqlite3
from .paths import DB_PATH

MIGRATIONS = [
    """
    CREATE TABLE IF NOT EXISTS event_registrations (
        user_id       INTEGER PRIMARY KEY,
        registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        status        INTEGER NOT NULL DEFAULT 0,  -- 0=не оплатил; 1=оплатил; 2=промокод
        promo_code    TEXT
    );
    """,

    """
    CREATE INDEX IF NOT EXISTS idx_event_reg_status
        ON event_registrations(status);
    """,
]


def apply_migrations():
    """
    Выполняет все SQL из MIGRATIONS.
    Безопасно: IF NOT EXISTS предотвращает ошибки.
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    for ddl in MIGRATIONS:
        cursor.executescript(ddl)

    conn.commit()
    conn.close()
