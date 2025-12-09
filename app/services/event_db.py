# app/services/event_db.py
import sqlite3
from typing import Optional, Tuple

from ..paths import DB_PATH


def is_agent_registered(user_id: int) -> bool:
    """
    Проверка: есть ли пользователь в основной таблице agents.
    """
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "SELECT 1 FROM agents WHERE user_id = ?",
            (user_id,),
        )
        return cur.fetchone() is not None


def upsert_event_registration(
    user_id: int,
    status: int,
    promo_code: Optional[str] = None,
) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO event_registrations (user_id, status, promo_code)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                status        = excluded.status,
                promo_code    = excluded.promo_code,
                registered_at = CURRENT_TIMESTAMP
            """,
            (user_id, status, promo_code),
        )
        conn.commit()


def get_event_registration(user_id: int) -> Optional[Tuple[int, Optional[str]]]:
    """
    Вернёт (status, promo_code) или None, если записи нет.
    """
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "SELECT status, promo_code FROM event_registrations WHERE user_id = ?",
            (user_id,),
        )
        row = cur.fetchone()
        return row if row is not None else None
