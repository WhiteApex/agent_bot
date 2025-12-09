import os
import json
import shutil
import sqlite3
from datetime import datetime
from aiogram import Bot
from aiogram.types import FSInputFile

from ..paths import BASE_DIR, DB_PATH

# === правильный путь к корню проекта ===
BACKUP_DIR = os.path.join(BASE_DIR, "backups")
CHAT_ID = -1002908470142   # ваш чат

os.makedirs(BACKUP_DIR, exist_ok=True)

async def schedule_backups(bot: Bot):
    """Планировщик: каждый час делает бэкап БД и JSON"""
    import asyncio

    async def hourly_job():
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")

        # SQLite-бэкап
        db_backup = os.path.join(BACKUP_DIR, f"bot_data_{ts}.db")
        shutil.copy(DB_PATH, db_backup)

        # JSON-бэкап (таблица agents)
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("SELECT * FROM agents")
        rows = cur.fetchall()
        cols = [d[0] for d in cur.description]
        conn.close()

        data = [dict(zip(cols, r)) for r in rows]
        json_path = os.path.join(BACKUP_DIR, f"agents_{ts}.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        # Отправляем файлы в чат
        await bot.send_document(CHAT_ID, FSInputFile(db_backup))
        await bot.send_document(CHAT_ID, FSInputFile(json_path))


    async def loop():
        while True:
            await hourly_job()
            await asyncio.sleep(3600)  # раз в час

    asyncio.create_task(loop())
