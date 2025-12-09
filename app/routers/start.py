# app/routers/start.py
from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery
from aiogram.enums import ChatMemberStatus
import sqlite3

from ..paths import DB_PATH
from ..config import settings
from ..services.invites import create_single_use_invite

from ..states import Flow
from ..texts import INTRO_MESSAGES, WELCOME, READY_FOR_QUIZ, ASK_NAME, REG_WELCOME, EVENT_ANNOUNCE_TEXT
from ..keyboards.common import kb_next, kb_start_quiz

from ..keyboards.event import kb_event_register


router = Router(name="start")

NAVIGATION_LINK = "https://t.me/c/2693111585/326"

def user_exists(user_id: int) -> bool:
    conn = sqlite3.connect(str(DB_PATH))
    try:
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM agents WHERE user_id = ?", (user_id,))
        return cur.fetchone() is not None
    finally:
        conn.close()

def _payload(message: Message) -> str:
    if not message.text:
        return ""
    parts = message.text.split(maxsplit=1)
    return parts[1].strip() if len(parts) == 2 else ""

async def _is_subscribed(bot, user_id: int) -> bool:
    try:
        m = await bot.get_chat_member(settings.CHANNEL_ID, user_id)
        return m.status in {
            ChatMemberStatus.MEMBER,
            ChatMemberStatus.ADMINISTRATOR,
            ChatMemberStatus.CREATOR,
        }
    except Exception:
        return False

async def _send_invite_or_nav(message: Message, already_registered_text_prefix: str = "") -> None:
    uid = message.from_user.id
    if await _is_subscribed(message.bot, uid):
        await message.answer(
            f"{already_registered_text_prefix}Вы уже подписаны на канал ✅\n\n"
            f"👉 Навигация по закрытому клубу:\n{NAVIGATION_LINK}"
        )
    else:
        invite = await create_single_use_invite(message.bot)
        link = getattr(invite, "invite_link", str(invite))
        prefix = already_registered_text_prefix or "Регистрация завершена ✅\n"
        await message.answer(f"{prefix}Вот ваша персональная ссылка для входа в канал:")
        await message.answer(link)

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    """
    /start логика:

    1) /start <любой_параметр, кроме 'excursion'>
       - если user_exists(uid)     → сразу анонс мероприятия
       - если НЕ user_exists(uid) → анкета (имя/тел/др) без квиза, потом анонс мероприятия

    2) /start excursion
       - если user_exists(uid)     → сразу инвайт/навигация (как раньше)
       - если НЕ user_exists(uid) → анкета, без квиза (skip_intro=True), потом инвайт/навигация

    3) /start без параметров
       - если user_exists(uid)     → навигация по клубу
       - если НЕ user_exists(uid) → анкета + квиз + ссылка в конце (старое поведение)
    """
    uid = message.from_user.id
    text = message.text or ""
    parts = text.split(maxsplit=1)
    payload = parts[1] if len(parts) == 2 else ""

    # ===== 1. СПЕЦ-СЦЕНАРИЙ МЕРОПРИЯТИЯ =====
    # Любой параметр, кроме 'excursion' — считаем, что это заход на мероприятие
    if payload and payload != "excursion":
        # Уже есть в базе → сразу анонс мероприятия
        if user_exists(uid):
            await state.clear()
            await send_event_announce(message)
            return

        # Нет в базе → запускаем анкету БЕЗ квиза, после неё покажем анонс мероприятия
        await state.clear()
        await state.update_data(event_flow=True)  # флаг: после анкеты идём в сценарий мероприятия

        await message.answer(REG_WELCOME)
        await message.answer(ASK_NAME)
        await state.set_state(Flow.ask_name)
        return

    # ===== 2–3. СТАРОЕ ПОВЕДЕНИЕ: 'excursion' ИЛИ /start БЕЗ ПАРАМЕТРА =====
    skip_param = (payload == "excursion")

    if user_exists(uid):
        await state.clear()

        if skip_param:
            # /start excursion для уже зарегистрированного:
            # старый сценарий: инвайт/навигация без блока 1
            await _send_invite_or_nav(
                message,
                already_registered_text_prefix="Вы уже зарегистрированы ✅\n",
            )
        else:
            # Обычный /start без параметра для уже зарегистрированного:
            # сразу навигация по клубу
            await message.answer(
                "Вы уже зарегистрированы ✅\n\n"
                f"👉 Навигация по закрытому клубу:\n{NAVIGATION_LINK}"
            )
        return

    # Пользователя нет в базе → стандартная анкета
    await state.clear()

    if skip_param:
        # /start excursion для НОВОГО:
        # отмечаем, что после анкеты надо пропустить интро/квиз (старый флаг)
        await state.update_data(skip_intro=True)

    await message.answer(REG_WELCOME)
    await message.answer(ASK_NAME)
    await state.set_state(Flow.ask_name)


async def send_event_announce(message: Message):
    """
    Этап 3: Анонс мероприятия (картинка + текст + кнопка 'Зарегистрироваться').
    """
    if EVENT_PHOTO_ID:
        await message.answer_photo(
            photo=EVENT_PHOTO_ID,
            caption=EVENT_ANNOUNCE_TEXT,
            reply_markup=kb_event_register(),
        )
    else:
        await message.answer(
            EVENT_ANNOUNCE_TEXT,
            reply_markup=kb_event_register(),
        )

# ====== интро/квиз (как было) ======
@router.callback_query(F.data == "next")
async def on_next(cq: CallbackQuery, state: FSMContext):
    await cq.answer()

    data = await state.get_data()
    idx = data.get("intro_index", 0)

    if idx < len(INTRO_MESSAGES):
        intro = INTRO_MESSAGES[idx]
        if getattr(intro, "video_file_id", None):
            await cq.message.answer_video(
                video=intro.video_file_id,
                caption=intro.text,
                reply_markup=kb_next(),
            )
        else:
            await cq.message.answer(intro.text, reply_markup=kb_next())

        await state.update_data(intro_index=idx + 1)
        return

    await cq.message.answer(READY_FOR_QUIZ, reply_markup=kb_start_quiz())

# ====== helper для вызова из финала анкеты ======
async def complete_registration_and_route(message: Message, state: FSMContext) -> bool:
    """
    Вызывается в конце анкеты, сразу после сохранения профиля.

    True  -> мы уже отреагировали (отправили навигацию или анонс мероприятия),
             state очищен — дальше ничего не делать.
    False -> ни один спец-флаг не выставлен — запускай обычный блок 1.
    """
    data = await state.get_data()

    # 1) Если стартовали по "особому" /start с payload → после анкеты показываем анонс мероприятия
    if data.get("event_flow"):
        await send_event_announce(message)
        await state.clear()
        return True

    # 2) Старый сценарий с пропуском интро (skip_intro)
    if data.get("skip_intro"):
        await _send_invite_or_nav(message)
        await state.clear()
        return True

    # 3) Обычный случай — дальше должен пойти интро/квиз
    return False


async def send_event_announce(message: Message):
    """
    Этап 3: Анонс мероприятия (картинка + текст + кнопка 'Зарегистрироваться').
    """
    photo_id = getattr(settings, "EVENT_PHOTO_ID", None)

    if photo_id:
        await message.answer_photo(
            photo=photo_id,
            caption=EVENT_ANNOUNCE_TEXT,
            reply_markup=kb_event_register(),
        )
    else:
        await message.answer(
            EVENT_ANNOUNCE_TEXT,
            reply_markup=kb_event_register(),
        )
