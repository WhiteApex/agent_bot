import sqlite3
import logging
from typing import Set, Dict, List
from pathlib import Path
from ..models import AgentInfo

from ..paths import DB_PATH

logger = logging.getLogger(__name__)

class SQLiteRepo:
    def __init__(self, db_path: str | Path = DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            # Таблица прошедших тест
            conn.execute("""
                CREATE TABLE IF NOT EXISTS passed_users (
                    user_id INTEGER PRIMARY KEY,
                    passed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Таблица агентов (ОБНОВЛЕНА - добавлено поле birthday)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS agents (
                    user_id INTEGER PRIMARY KEY,
                    name TEXT,
                    agency TEXT,
                    phone TEXT,
                    birthday TEXT,
                    invite_link TEXT,
                    username    TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Таблица админов
            conn.execute("""
                CREATE TABLE IF NOT EXISTS admins (
                    user_id INTEGER PRIMARY KEY,
                    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Миграция: добавляем поле birthday если его нет в существующей таблице
            try:
                cursor = conn.execute("PRAGMA table_info(agents)")
                columns = [column[1] for column in cursor.fetchall()]
                
                if 'birthday' not in columns:
                    conn.execute("ALTER TABLE agents ADD COLUMN birthday TEXT NOT NULL DEFAULT ''")
                    logger.info("Миграция: добавлено поле birthday в таблицу agents")
            except Exception as e:
                logger.error(f"Ошибка при миграции таблицы agents: {e}")
            
            conn.commit()
    def mark_passed(self, user_id: int) -> None:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO passed_users (user_id) VALUES (?)",
                    (user_id,)
                )
                conn.commit()
    def all_agents(self) -> Set[int]:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("SELECT user_id FROM agents")
            return {row[0] for row in cursor.fetchall()}


    def get_all_time_stats(self) -> int:
            """Всего пользователей прошло через бота"""
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute("SELECT COUNT(DISTINCT user_id) FROM passed_users")
                return cursor.fetchone()[0]

    def get_monthly_stats(self) -> int:
            """Пользователей за текущий месяц"""
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(
                    "SELECT COUNT(DISTINCT user_id) FROM passed_users "
                    "WHERE strftime('%Y-%m', passed_at) = strftime('%Y-%m', 'now')"
                )
                return cursor.fetchone()[0]
            
    def ensure_event_registrations_table(self) -> None:
        """Создаёт таблицу регистраций на мероприятия, если её ещё нет."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS event_registrations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    phone TEXT NOT NULL,
                    event_code TEXT NOT NULL,
                    is_free INTEGER NOT NULL DEFAULT 0,
                    promo_used INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )"""
            )
            conn.execute(
                """CREATE UNIQUE INDEX IF NOT EXISTS idx_event_registrations_user_event
                       ON event_registrations(user_id, event_code)"""
            )
            conn.commit()

    def get_event_registration(self, user_id: int, event_code: str) -> Dict | None:
        """Возвращает регистрацию пользователя на событие или None."""
        self.ensure_event_registrations_table()
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """SELECT id, user_id, phone, event_code, is_free, promo_used, status, created_at
                   FROM event_registrations
                   WHERE user_id = ? AND event_code = ?""",
                (user_id, event_code),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return {
                "id": row[0],
                "user_id": row[1],
                "phone": row[2],
                "event_code": row[3],
                "is_free": bool(row[4]),
                "promo_used": bool(row[5]),
                "status": row[6],
                "created_at": row[7],
            }

    def create_event_registration(
        self,
        user_id: int,
        phone: str,
        event_code: str,
        is_free: bool,
        promo_used: bool,
        status: str = "confirmed",
    ) -> int:
        """Создаёт (или обновляет) регистрацию и возвращает её id."""
        self.ensure_event_registrations_table()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT OR REPLACE INTO event_registrations
                       (user_id, phone, event_code, is_free, promo_used, status)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                (user_id, phone, event_code, int(is_free), int(promo_used), status),
            )
            conn.commit()
            cursor = conn.execute(
                """SELECT id FROM event_registrations
                   WHERE user_id = ? AND event_code = ?""",
                (user_id, event_code),
            )
            row = cursor.fetchone()
            return row[0] if row else 0

    def get_event_registrations_for_export(self, event_code: str) -> List[Dict]:
        """Возвращает список регистраций для выгрузки по номеру телефона."""
        self.ensure_event_registrations_table()
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """SELECT user_id, phone, is_free, promo_used, status, created_at
                   FROM event_registrations
                   WHERE event_code = ?
                   ORDER BY created_at""",
                (event_code,),
            )
            rows = cursor.fetchall()
            result: List[Dict] = []
            for row in rows:
                result.append(
                    {
                        "user_id": row[0],
                        "phone": row[1],
                        "is_free": bool(row[2]),
                        "promo_used": bool(row[3]),
                        "status": row[4],
                        "created_at": row[5],
                    }
                )
            return result
    def ensure_qtickets_orders_table(self) -> None:
        """Создаёт таблицу заказов Qtickets, если её ещё нет."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS qtickets_orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    event_code TEXT NOT NULL,
                    qt_order_id INTEGER NOT NULL,
                    qt_uniqid TEXT,
                    payment_url TEXT,
                    payed INTEGER NOT NULL DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )"""
            )
            conn.execute(
                """CREATE UNIQUE INDEX IF NOT EXISTS idx_qtickets_orders_qt_order
                       ON qtickets_orders(qt_order_id)"""
            )
            conn.commit()

    def save_qtickets_order(
        self,
        user_id: int,
        event_code: str,
        qt_order_id: int,
        qt_uniqid: str | None,
        payment_url: str | None,
        payed: bool,
    ) -> int:
        """
        Создаёт или обновляет заказ Qtickets, возвращает внутренний id записи.
        Вызывается после успешного создания заказа в API Qtickets.
        """
        self.ensure_qtickets_orders_table()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT OR REPLACE INTO qtickets_orders
                       (user_id, event_code, qt_order_id, qt_uniqid, payment_url, payed, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)""",
                (user_id, event_code, qt_order_id, qt_uniqid, payment_url, int(payed)),
            )
            conn.commit()
            cursor = conn.execute(
                """SELECT id FROM qtickets_orders WHERE qt_order_id = ?""",
                (qt_order_id,),
            )
            row = cursor.fetchone()
            return row[0] if row else 0

    def update_qtickets_order_status(self, qt_order_id: int, payed: bool) -> None:
        """
        Обновляет статус оплаты заказа (можно вызывать из вебхука или по крону).
        """
        self.ensure_qtickets_orders_table()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """UPDATE qtickets_orders
                   SET payed = ?, updated_at = CURRENT_TIMESTAMP
                   WHERE qt_order_id = ?""",
                (int(payed), qt_order_id),
            )
            conn.commit()

    def get_qtickets_order_by_user(
        self, user_id: int, event_code: str
    ) -> Dict | None:
        """
        Получает заказ Qtickets для пользователя по коду события (если есть).
        Удобно для проверки: уже есть заказ или надо создать новый.
        """
        self.ensure_qtickets_orders_table()
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """SELECT id, user_id, event_code, qt_order_id, qt_uniqid,
                          payment_url, payed, created_at, updated_at
                   FROM qtickets_orders
                   WHERE user_id = ? AND event_code = ?""",
                (user_id, event_code),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return {
                "id": row[0],
                "user_id": row[1],
                "event_code": row[2],
                "qt_order_id": row[3],
                "qt_uniqid": row[4],
                "payment_url": row[5],
                "payed": bool(row[6]),
                "created_at": row[7],
                "updated_at": row[8],
            }


    def get_weekly_stats(self) -> Dict[str, int]:
            """Статистика по дням текущей недели"""
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute("""
                    SELECT 
                        date(passed_at) as day,
                        COUNT(DISTINCT user_id) as count
                    FROM passed_users 
                    WHERE passed_at >= date('now', 'weekday 0', '-6 days')
                    GROUP BY date(passed_at)
                    ORDER BY day
                """)
                results = cursor.fetchall()
                
                # Создаем словарь с днями недели
                week_stats = {}
                for day_date, count in results:
                    day_name = self._get_weekday_name(day_date)
                    week_stats[day_name] = count
                    
                return week_stats

    def _get_weekday_name(self, date_str: str) -> str:
            """Получаем название дня недели на русском"""
            days = {
                'Monday': 'Понедельник',
                'Tuesday': 'Вторник',
                'Wednesday': 'Среда', 
                'Thursday': 'Четверг',
                'Friday': 'Пятница',
                'Saturday': 'Суббота',
                'Sunday': 'Воскресенье'
            }
            
            # Конвертируем дату в день недели на английском
            cursor = sqlite3.connect(self.db_path).execute(
                "SELECT strftime('%w', ?)", (date_str,)
            )
            day_num = int(cursor.fetchone()[0])
            
            # SQLite: 0=воскресенье, 1=понедельник...
            day_map = {1: 'Monday', 2: 'Tuesday', 3: 'Wednesday', 4: 'Thursday', 
                    5: 'Friday', 6: 'Saturday', 0: 'Sunday'}
            
            return days[day_map[day_num]]


    def all_passed(self) -> Set[int]:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute("SELECT user_id FROM passed_users")
                return {row[0] for row in cursor.fetchall()}

        # Agents methods
    def save_agent(self, user_id: int, info: AgentInfo) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT OR REPLACE INTO agents
            (user_id, name, agency, phone, birthday, invite_link, username)
            VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (user_id,
             info['name'],
             info['agency'],
             info['phone'],
             info['birthday'],
             info['invite_link'],
             info.get('username'))
            )
            conn.commit()

    def agents_count(self) -> int:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute("SELECT COUNT(*) FROM agents")
                return cursor.fetchone()[0]
    def get_agent(self, user_id: int) -> Dict:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(
                    "SELECT name, agency, phone, birthday, invite_link, username FROM agents WHERE user_id = ?",
                    (user_id,)
                )
                row = cursor.fetchone()
                if row:
                    return {
                        'name': row[0],
                        'agency': row[1],
                        'phone': row[2],
                        'birthday': row[3],  # ← ДОБАВЛЯЕМ
                        'invite_link': row[4],
                        'username': row[5]
                }
            return {}
        # Admin methods
    def add_admin(self, user_id: int) -> bool:
            try:
                with sqlite3.connect(self.db_path) as conn:
                    conn.execute(
                        "INSERT OR IGNORE INTO admins (user_id) VALUES (?)",
                        (user_id,)
                    )
                    conn.commit()
                    return conn.total_changes > 0
            except sqlite3.Error:
                return False

    def get_admins(self) -> List[int]:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute("SELECT user_id FROM admins")
                return [row[0] for row in cursor.fetchall()]

    def is_admin(self, user_id: int) -> bool:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(
                    "SELECT 1 FROM admins WHERE user_id = ?",
                    (user_id,)
                )
                return cursor.fetchone() is not None    
        
        

# Создаем экземпляр репозитория
repo = SQLiteRepo()