# app/agents_commands.py
import csv
import math
import sqlite3
import time
from pathlib import Path
from aiogram import Router, F
from aiogram.types import Message, FSInputFile

from .paths import DB_PATH, DATA_DIR

agents_router = Router()

PAGE_SIZE = 50
EXPORTS_DIR = DATA_DIR / "exports"
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=? LIMIT 1",
        (name,),
    ).fetchone()
    return bool(row)

def _get_columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [r[1] for r in conn.execute(f'PRAGMA table_info("{table}")').fetchall()]

def _count_rows(conn: sqlite3.Connection, table: str) -> int:
    row = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()
    return int(row[0]) if row else 0

def _fetch_page(conn: sqlite3.Connection, table: str, columns: list[str], page: int, page_size: int):
    offset = (page - 1) * page_size
    cols = ", ".join(f'"{c}"' for c in columns)
    sql = f'SELECT {cols} FROM "{table}" ORDER BY ROWID LIMIT ? OFFSET ?'
    return conn.execute(sql, (page_size, offset)).fetchall()

def _format_table(rows: list[tuple], columns: list[str], max_width: int = 4096) -> str:
    # простое табличное форматирование в моноширинном блоке, ужимаем длинные значения
    str_rows = []
    maxlen = {c: len(c) for c in columns}
    # превратим в строки и ограничим длину ячейки
    def cell(x):
        s = "" if x is None else str(x)
        return s.replace("\n", " ")[:64]  # обрежем очень длинные
    mat = []
    for r in rows:
        rr = [cell(v) for v in r]
        mat.append(rr)
        for c, v in zip(columns, rr):
            if len(v) > maxlen[c]:
                maxlen[c] = len(v)
    # соберём строки
    header = " | ".join(c.ljust(maxlen[c]) for c in columns)
    sep = "-+-".join("-" * maxlen[c] for c in columns)
    str_rows.append(header)
    str_rows.append(sep)
    for rr in mat:
        str_rows.append(" | ".join(v.ljust(maxlen[c]) for v, c in zip(rr, columns)))
    out = "```\n" + "\n".join(str_rows) + "\n```"
    # если вдруг слишком длинно — отрежем низ (сообщим)
    if len(out) > max_width:
        out = out[: max_width - 20] + "\n...\n```"
    return out

@agents_router.message(F.text.regexp(r"^/agents(\s+\d+)?$"))
async def cmd_agents(message: Message):
    """
    /agents           -> страница 1
    /agents 2         -> страница 2
    /agents 3         -> страница 3
    """
    # номер страницы
    parts = (message.text or "").strip().split()
    page = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 1
    page = max(1, page)

    try:
        with sqlite3.connect(str(DB_PATH)) as conn:
            if not _table_exists(conn, "agents"):
                return await message.reply("Таблица `agents` не найдена в базе.")

            cols = _get_columns(conn, "agents")
            if not cols:
                return await message.reply("У таблицы `agents` нет колонок.")

            total = _count_rows(conn, "agents")
            if total == 0:
                return await message.reply("Таблица `agents` пуста.")

            pages = max(1, math.ceil(total / PAGE_SIZE))
            if page > pages:
                page = pages

            rows = _fetch_page(conn, "agents", cols, page, PAGE_SIZE)
    except Exception as e:
        return await message.reply(f"Ошибка при чтении базы: {e}")

    preview = _format_table(rows, cols)
    await message.reply(
        f"Список агентов (стр. {page}/{pages}, всего {total}):\n{preview}",
        parse_mode="Markdown"
    )
    if page < pages:
        await message.reply(f"Следующая страница: `/agents {page+1}`", parse_mode="Markdown")

@agents_router.message(F.text == "/agents_csv")
async def cmd_agents_csv(message: Message):
    """
    Выгрузка всей таблицы agents в CSV.
    """
    ts = time.strftime("%Y%m%d-%H%M%S")
    out_path = EXPORTS_DIR / f"agents-{ts}.csv"

    try:
        with sqlite3.connect(str(DB_PATH)) as conn:
            if not _table_exists(conn, "agents"):
                return await message.reply("Таблица `agents` не найдена в базе.")
            cols = _get_columns(conn, "agents")
            if not cols:
                return await message.reply("У таблицы `agents` нет колонок.")
            cols_sql = ", ".join(f'"{c}"' for c in cols)
            rows = conn.execute(f'SELECT {cols_sql} FROM "agents" ORDER BY ROWID').fetchall()

        # записываем CSV в UTF-8 с BOM, чтобы Excel открыл корректно
        with out_path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f, quoting=csv.QUOTE_MINIMAL)
            writer.writerow(cols)
            writer.writerows(rows)

    except Exception as e:
        return await message.reply(f"Ошибка при экспорте: {e}")

    await message.reply_document(
        FSInputFile(str(out_path)),
        caption=f"Экспорт `agents`: {len(rows)} строк"
    )
