
import os
import sqlite3
from datetime import datetime
from aiogram import Bot
from aiogram.types import Message
from aiogram.enums import ParseMode

from ..paths import DB_PATH

# === путь к корню проекта (V2) ===
CHAT_ID = -1003162171225   # ваш чат

def get_today_birthdays():
    today = datetime.now().strftime("%d.%m")
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    # берём username, чтобы делать кликабельную ссылку
    cur.execute("SELECT name, agency, phone, username FROM agents WHERE birthday = ?", (today,))
    rows = cur.fetchall()
    conn.close()
    return rows

def _format_lines(rows):
    lines = []
    for name, agency, phone, username in rows:
        if username:  # кликабельное имя -> ЛС
            line = f'🎉 Сегодня день рождения у <a href="https://t.me/{username}">{name}</a>'
            if agency:
                line += f" ({agency})"
        else:         # нет username -> показываем телефон
            line = f"🎉 Сегодня день рождения у {name}"
            if agency:
                line += f" ({agency})"
            if phone:
                line += f" — {phone}"
        lines.append(line)
    return lines

async def send_today_birthdays(bot: Bot):
    rows = get_today_birthdays()
    if not rows:
        return
    lines = _format_lines(rows)
    await bot.send_message(CHAT_ID, "\n".join(lines), parse_mode=ParseMode.HTML)

# команда для теста (для админа)
async def test_birthdays(message: Message, bot: Bot):
    rows = get_today_birthdays()
    if not rows:
        await message.answer("Сегодня ни у кого нет дня рождения 🎂")
        return
    lines = _format_lines(rows)
    await message.answer("Тестовый вывод:\n" + "\n".join(lines), parse_mode=ParseMode.HTML)

# ежедневный планировщик
async def schedule_birthdays(bot: Bot):
    import asyncio
    from datetime import time, datetime as dt, timedelta

    async def daily_job():
        await send_today_birthdays(bot)

    async def loop():
        while True:
            now = dt.now()
            target = dt.combine(now.date(), time(9, 0))  # каждый день в 09:00
            if now >= target:
                target = target + timedelta(days=1)
            await asyncio.sleep((target - now).total_seconds())
            await daily_job()

    asyncio.create_task(loop())
