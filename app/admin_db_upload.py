# app/admin_db_upload.py
import os
import sqlite3
import time
from pathlib import Path
from aiogram import Router, F
from aiogram.types import Message, Document, FSInputFile
from aiogram.exceptions import TelegramAPIError

from .paths import DB_PATH, DATA_DIR

router = Router()

# Укажите свои ID админов
ADMIN_IDS = {353090716}  # <-- замените на ваши Telegram user_id

BACKUP_DIR = DATA_DIR / "backups"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

MAX_DB_BYTES = 200 * 1024 * 1024  # ограничение размера на всякий случай (200 МБ)

def _is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

def _validate_sqlite_file(path: Path) -> tuple[bool, str]:
    """Быстрая проверка: расширение, заголовок SQLite, PRAGMA integrity_check."""
    # Разрешим .db и .sqlite (на всякий)
    if path.suffix.lower() not in {".db", ".sqlite"}:
        return False, "Файл должен иметь расширение .db или .sqlite"

    # Проверка заголовка
    try:
        with path.open("rb") as f:
            header = f.read(16)
        if not header.startswith(b"SQLite format 3\x00"):
            return False, "Файл не похож на SQLite-базу (неверный заголовок)"
    except Exception as e:
        return False, f"Не удалось прочитать файл: {e}"

    # Проверка целостности (read-only, чтобы не трогать файл)
    try:
        # подключаемся в режиме только чтение
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            row = con.execute("PRAGMA integrity_check").fetchone()
            if not row:
                return False, "integrity_check не вернул результат"
            result = row[0]
            if result != "ok":
                return False, f"integrity_check: {result}"
        finally:
            con.close()
    except Exception as e:
        return False, f"Ошибка при проверке базы: {e}"

    return True, "ok"

def _backup_current_db() -> Path | None:
    """Создаёт бэкап текущей БД, если она существует. Возвращает путь к бэкапу или None."""
    if DB_PATH.exists():
        stamp = time.strftime("%Y%m%d-%H%M%S")
        backup_path = BACKUP_DIR / f"db-backup-{stamp}.db"
        try:
            # делаем копию через встроенный backup API — корректно с открытыми коннектами
            with sqlite3.connect(str(DB_PATH)) as src, sqlite3.connect(str(backup_path)) as dst:
                src.backup(dst)  # полный снапшот
            return backup_path
        except Exception:
            # запасной вариант — файловая копия
            try:
                import shutil
                shutil.copy2(DB_PATH, backup_path)
                return backup_path
            except Exception:
                return None
    return None


def _table_names(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute("""
        SELECT name FROM sqlite_master 
        WHERE type='table' AND name NOT LIKE 'sqlite_%'
        ORDER BY name
    """).fetchall()
    return [r[0] for r in rows]

@router.message(
    (F.text == "/db_merge") | 
    (F.caption == "/db_merge") | 
    (F.caption and F.caption.startswith("/db_merge"))
)
async def merge_db_command(message: Message):
    if not _is_admin(message.from_user.id):
        return await message.reply("Эта команда только для администратора.")

    doc: Document | None = None
    if message.document:
        doc = message.document
    elif message.reply_to_message and message.reply_to_message.document:
        doc = message.reply_to_message.document

    if not doc:
        return await message.reply("Пришлите .db файлом с подписью /db_merge или ответьте /db_merge на сообщение с файлом.")

    if doc.file_size and doc.file_size > MAX_DB_BYTES:
        return await message.reply("Файл слишком большой.")

    tmp_path = DATA_DIR / f"_merge_tmp_{int(time.time())}.db"
    try:
        file = await message.bot.get_file(doc.file_id)
        await message.bot.download_file(file.file_path, destination=str(tmp_path))
    except TelegramAPIError as e:
        return await message.reply(f"Не удалось скачать файл: {e}")

    ok, info = _validate_sqlite_file(tmp_path)
    if not ok:
        tmp_path.unlink(missing_ok=True)
        return await message.reply(f"Проверка файла не пройдена: {info}")

    backup = _backup_current_db()

    inserted_total = 0
    processed = []
    skipped = []

    try:
        with sqlite3.connect(str(DB_PATH)) as conn:
            conn.execute("PRAGMA foreign_keys=OFF")
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("BEGIN IMMEDIATE")

            conn.execute("ATTACH DATABASE ? AS upd", (str(tmp_path),))

            upd_tables = [r[0] for r in conn.execute(
                "SELECT name FROM upd.sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()]

            for t in upd_tables:
                cols_upd = [r[1] for r in conn.execute(f'PRAGMA upd.table_info("{t}")').fetchall()]
                cols_cur = [r[1] for r in conn.execute(f'PRAGMA main.table_info("{t}")').fetchall()]

                if not cols_cur:
                    skipped.append((t, "нет таблицы в текущей БД"))
                    continue

                # Сверяем по именам столбцов (порядок не важен)
                if set(cols_upd) != set(cols_cur):
                    skipped.append((t, "разные столбцы"))
                    continue

                # Выравниваем порядок под текущую БД и экранируем имена
                ordered_cols = [c for c in cols_cur if c in cols_upd]
                col_list = ", ".join([f'"{c}"' for c in ordered_cols])

                # Вставляем все строки из upd, которых НЕТ в main (полное совпадение по всем колонкам)
                sql = f'''
                    INSERT INTO "{t}" ({col_list})
                    SELECT {col_list} FROM upd."{t}"
                    EXCEPT
                    SELECT {col_list} FROM main."{t}";
                '''

                before = conn.total_changes
                conn.execute(sql)
                inserted = conn.total_changes - before
                inserted_total += max(0, inserted)
                processed.append((t, max(0, inserted)))

            conn.execute("COMMIT")
            conn.execute("DETACH DATABASE upd")

    except Exception as e:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        tmp_path.unlink(missing_ok=True)
        return await message.reply(f"Ошибка при слиянии: {e}")

    tmp_path.unlink(missing_ok=True)

    # Краткий отчёт
    lines = [f"✅ Мёрдж завершён. Добавлено строк: **{inserted_total}**.", f"`Текущая БД: {DB_PATH}`"]
    if backup:
        lines.append(f"`Бэкап: {backup}`")
    if processed:
        lines.append("\n**Обработанные таблицы:**\n" + "\n".join([f"• {t}: +{n}" for t, n in processed]))
    if skipped:
        lines.append("\n**Пропущено:**\n" + "\n".join([f"• {t} — {why}" for t, why in skipped]))
    await message.reply("\n".join(lines), parse_mode="Markdown")
