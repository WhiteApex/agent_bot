# app/routers/profile.py
from aiogram import Router, F, Bot
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from typing import Optional
import re

from ..states import Flow
from ..texts import (
    ASK_NAME,
    ASK_AGENCY,
    ASK_PHONE,
    ASK_BIRTHDAY,
    WELCOME,
)
from ..keyboards.common import kb_next
from ..repositories.sqlite_repo import repo
from ..config import settings
from ..routers.start import complete_registration_and_route  # ⬅️ ДОБАВЛЕНО

router = Router(name="profile")

# ---------- helpers ----------

PHONE_RE = re.compile(r"\+?\d[\d\s\-()]{7,}")

def _is_valid_phone(text: str) -> bool:
    return bool(PHONE_RE.fullmatch(text.strip()))

def _validate_birthday_ddmm(text: str) -> Optional[str]:
    """
    Принимаем ДД.ММ (без года). Возвращаем нормализованную строку или None, если формат неверный.
    """
    t = (text or "").strip()
    parts = t.split(".")
    if len(parts) != 2:
        return None
    try:
        day, month = map(int, parts)
    except Exception:
        return None
    if not (1 <= month <= 12):
        return None
    if not (1 <= day <= 31):
        return None
    if month in (4, 6, 9, 11) and day > 30:
        return None
    if month == 2 and day > 29:
        return None
    # нормализуем: 3.9 -> 03.09
    return f"{day:02d}.{month:02d}"

# ---------- flow handlers ----------

@router.message(Flow.ask_name)
async def handle_name(message: Message, state: FSMContext):
    name = (message.text or "").strip()
    if not name:
        await message.answer(ASK_NAME)
        return
    await state.update_data(name=name)
    await message.answer(ASK_AGENCY)
    await state.set_state(Flow.ask_agency)

@router.message(Flow.ask_agency)
async def handle_agency(message: Message, state: FSMContext):
    agency = (message.text or "").strip()
    if not agency:
        await message.answer(ASK_AGENCY)
        return
    await state.update_data(agency=agency)
    await message.answer(ASK_PHONE)
    await state.set_state(Flow.ask_phone)

@router.message(Flow.ask_phone)
async def handle_phone(message: Message, state: FSMContext):
    phone = (message.text or "").strip()
    if not _is_valid_phone(phone):
        await message.answer("❌ Неверный телефон. Введите в формате +79991234567")
        return
    await state.update_data(phone=phone)
    await message.answer(ASK_BIRTHDAY)
    await state.set_state(Flow.ask_birthday)

@router.message(Flow.ask_birthday)
async def handle_birthday_and_route(message: Message, state: FSMContext, bot: Bot):
    user_id = message.from_user.id
    normalized = _validate_birthday_ddmm(message.text)
    if not normalized:
        await message.answer(
            "❌ Неверный формат даты. Введите *ДД.ММ* (например: 15.03 или 3.09)",
            parse_mode="Markdown"
        )
        return

    data = await state.get_data()
    name = data.get("name")
    agency = data.get("agency")
    phone = data.get("phone")

    if not (name and agency and phone):
        await message.answer("Произошёл сбой заполнения анкеты. Давайте начнём заново: /start")
        await state.clear()
        return

    # сохраняем/обновляем профиль в SQLite
    repo.save_agent(user_id, {
        "name": name,
        "agency": agency,
        "phone": phone,
        "birthday": normalized,
        "invite_link": data.get("invite_link", ""),
        "username": message.from_user.username,
    })

    # 🚀 ПРОВЕРКА: если стартовали по ?start=excursion (skip_intro=True) —
    # не запускаем видео/квиз, а сразу выдаём ссылку / навигацию.
    if await complete_registration_and_route(message, state):
        return  # всё сделано — блок 1 не нужен

    # === обычное поведение ===
    from ..texts import WELCOME  # чтобы избежать циклических импортов
    await message.answer(WELCOME, reply_markup=kb_next())
    await state.update_data(intro_index=0)
    await state.set_state(Flow.intro_index)
