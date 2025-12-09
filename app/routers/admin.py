import asyncio
import uuid
from datetime import datetime, timedelta, timezone

from aiogram import F, Router, Bot
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.utils.keyboard import InlineKeyboardBuilder

from ..repositories.sqlite_repo import repo
from ..config import settings
from app.services.birthdays import test_birthdays

router = Router(name="admin")

MOSCOW_TZ = timezone(timedelta(hours=3))

# In-memory хранилище черновиков рассылок
pending_broadcasts: dict[str, dict] = {}
def _is_admin(message: Message) -> bool:
    return message.from_user and message.from_user.id in settings.all_admin_ids

@router.message(Command("add_admin"))
async def cmd_add_admin(message: Message):
    if not _is_admin(message):
        return
    
    try:
        new_admin_id = int(message.text.split()[1])
        if repo.add_admin(new_admin_id):
            await message.answer(f"✅ Пользователь {new_admin_id} добавлен в админы")
        else:
            await message.answer("⚠️ Этот пользователь уже админ")
    except (IndexError, ValueError):
        await message.answer("Использование: /add_admin <user_id>")

def _is_admin_user(user_id: int) -> bool:
    return repo.is_admin(user_id) or user_id == settings.ADMIN_CHAT_ID


@router.message(Command("list_admins"))
async def cmd_list_admins(message: Message):
    if not _is_admin(message):
        return
    
    admins = repo.get_admins()
    main_admin = settings.ADMIN_CHAT_ID
    admins_list = f"👑 Главный админ: {main_admin}\n"
    admins_list += "👥 Дополнительные админы:\n"
    
    if admins:
        for admin_id in admins:
            admins_list += f"• {admin_id}\n"
    else:
        admins_list += "• Нет дополнительных админов\n"
    
    await message.answer(admins_list)

@router.message(Command("stats"))
async def cmd_stats(message: Message):
    if not _is_admin(message):
        return
    total = len(repo.all_passed())
    agents = repo.agents_count()
    await message.answer(
        f"Статистика:\nПрошли тест (сессий): <b>{total}</b>\nАнкет заполнено: <b>{agents}</b>"
    )

@router.message(Command("broadcast"))
async def cmd_broadcast(message: Message):
    if not _is_admin_user(message.from_user.id):
        return

    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Использование: /broadcast текст сообщения")
        return

    text = parts[1].strip()
    if not text:
        await message.answer("Пустое сообщение рассылать нельзя")
        return

    broadcast_id = str(uuid.uuid4())
    pending_broadcasts[broadcast_id] = {
        "type": "now",
        "text": text,
        "created_by": message.from_user.id,
        "created_at": datetime.now(),
    }

    kb = InlineKeyboardBuilder()
    kb.button(
        text="✅ Отправить агентам",
        callback_data=f"broadcast_send:{broadcast_id}",
    )
    kb.button(
        text="❌ Отмена",
        callback_data=f"broadcast_cancel:{broadcast_id}",
    )
    kb.adjust(1)

    await message.answer(
        "Вот что **получат АГЕНТЫ**:\n\n"
        f"{text}\n\n"
        "Отправлять?",
        reply_markup=kb.as_markup(),
        parse_mode="Markdown",
    )

@router.callback_query(F.data.startswith("broadcast_send:"))
async def cq_broadcast_send(callback: CallbackQuery, bot):
    if not _is_admin_user(callback.from_user.id):
        await callback.answer("Нет прав", show_alert=True)
        return

    broadcast_id = callback.data.split(":", 1)[1]
    data = pending_broadcasts.pop(broadcast_id, None)

    if not data:
        await callback.answer("Эта рассылка больше недоступна", show_alert=True)
        return

    text = data["text"]

    user_ids = repo.all_agents()
    sent, failed = 0, 0

    for uid in user_ids:
        try:
            await bot.send_message(uid, text)
            sent += 1
        except Exception:
            failed += 1

    # Обновляем превью-сообщение в чате админа
    if callback.message:
        await callback.message.edit_text(
            "Рассылка отправлена.\n\n"
            f"Текст:\n{text}\n\n"
            f"Успешно: {sent}, ошибок: {failed}"
        )

    await callback.answer("Рассылка отправлена")

@router.callback_query(F.data.startswith("broadcast_cancel:"))
async def cq_broadcast_cancel(callback: CallbackQuery):
    if not _is_admin_user(callback.from_user.id):
        await callback.answer("Нет прав", show_alert=True)
        return

    broadcast_id = callback.data.split(":", 1)[1]
    pending_broadcasts.pop(broadcast_id, None)

    if callback.message:
        await callback.message.edit_text("Рассылка отменена админом.")

    await callback.answer("Отменено")


@router.message(Command("broadcast_at"))
async def cmd_broadcast_at(message: Message):
    if not _is_admin_user(message.from_user.id):
        return

    parts = message.text.split(maxsplit=2)
    if len(parts) < 3:
        await message.answer("Использование: /broadcast_at HH:MM текст сообщения")
        return

    time_str = parts[1]
    text = parts[2].strip()
    if not text:
        await message.answer("Пустое сообщение рассылать нельзя")
        return

    # Парсим время по МСК
    try:
        hour, minute = map(int, time_str.split(":"))
        if not (0 <= hour < 24 and 0 <= minute < 60):
            raise ValueError
    except ValueError:
        await message.answer("Некорректное время. Формат: HH:MM, например 21:30")
        return

    now_moscow = datetime.now(MOSCOW_TZ)
    target = now_moscow.replace(hour=hour, minute=minute, second=0, microsecond=0)

    # Если на сегодня уже прошло — переносим на завтра
    if target <= now_moscow:
        target += timedelta(days=1)

    broadcast_id = str(uuid.uuid4())
    pending_broadcasts[broadcast_id] = {
        "type": "at",
        "text": text,
        "run_at": target,
        "created_by": message.from_user.id,
        "created_at": datetime.now(),
    }

    kb = InlineKeyboardBuilder()
    kb.button(
        text=f"✅ Подтвердить рассылку на {target.strftime('%d.%m %H:%M')} МСК",
        callback_data=f"broadcast_at_send:{broadcast_id}",
    )
    kb.button(
        text="❌ Отмена",
        callback_data=f"broadcast_cancel:{broadcast_id}",
    )
    kb.adjust(1)

    await message.answer(
        "ПЛАНИРУЕМАЯ РАССЫЛКА ДЛЯ АГЕНТОВ\n\n"
        f"Время по МСК: {target.strftime('%d.%m %H:%M')}\n\n"
        "Текст, который получат агенты:\n\n"
        f"{text}\n\n"
        "Подтвердить отправку?",
        reply_markup=kb.as_markup(),
    )


@router.callback_query(F.data.startswith("broadcast_at_send:"))
async def cq_broadcast_at_send(callback: CallbackQuery, bot):
    if not _is_admin_user(callback.from_user.id):
        await callback.answer("Нет прав", show_alert=True)
        return

    broadcast_id = callback.data.split(":", 1)[1]
    data = pending_broadcasts.get(broadcast_id)

    if not data:
        await callback.answer("Эта рассылка больше недоступна", show_alert=True)
        return

    if data.get("type") != "at":
        await callback.answer("Неверный тип рассылки", show_alert=True)
        return

    text = data["text"]
    run_at: datetime = data["run_at"]

    now_moscow = datetime.now(MOSCOW_TZ)
    delay = (run_at - now_moscow).total_seconds()
    if delay <= 0:
        delay = 1  # на всякий случай

    user_ids = repo.all_agents()

    if callback.message:
        await callback.message.edit_text(
            "Отложенная рассылка подтверждена.\n\n"
            f"Время по МСК: {run_at.strftime('%d.%m %H:%M')}\n"
            f"Количество агентов: {len(user_ids)}\n\n"
            f"Текст:\n{text}"
        )

    await callback.answer("Рассылка запланирована")

    async def send_later():
        await asyncio.sleep(delay)
        sent, failed = 0, 0
        for uid in user_ids:
            try:
                await bot.send_message(uid, text)
                sent += 1
            except Exception:
                failed += 1

        try:
            await bot.send_message(
                settings.ADMIN_CHAT_ID,
                "Отложенная рассылка для агентов выполнена.\n\n"
                f"Время по МСК: {run_at.strftime('%d.%m %H:%M')}\n"
                f"Успешно: {sent}, ошибок: {failed}\n\n"
                f"Текст:\n{text}",
            )
        except Exception:
            pass

        # после отправки можно убрать черновик
        pending_broadcasts.pop(broadcast_id, None)

    asyncio.create_task(send_later())


@router.message(Command("reset"))
async def cmd_reset(message: Message, state: FSMContext):
    if not _is_admin(message):
        return
    await state.clear()
    await message.answer("Состояние сброшено. Нажмите /start, чтобы начать заново.")

# Хендлеры для получения file_id (ТОЛЬКО для админов)
@router.message(F.video)
async def get_video_id(message: Message):
    if not _is_admin(message):
        return  # Не админы не получают ответ
    
    video = message.video
    await message.answer(
        f"🎥 <b>Video file_id:</b>\n"
        f"<code>{video.file_id}</code>\n\n"
        f"📏 <b>Duration:</b> {video.duration}s\n"
        f"📊 <b>Size:</b> {video.file_size // 1024 if video.file_size else 0} KB\n"
        f"📐 <b>Resolution:</b> {video.width}x{video.height}",
        parse_mode="HTML"
    )

@router.message(F.photo)
async def get_photo_id(message: Message):
    if not _is_admin(message):
        return
    
    photo = message.photo[-1]  # Берем самую большую версию фото
    await message.answer(
        f"🖼️ <b>Photo file_id:</b>\n"
        f"<code>{photo.file_id}</code>\n\n"
        f"📊 <b>Size:</b> {photo.file_size // 1024 if photo.file_size else 0} KB\n"
        f"📐 <b>Resolution:</b> {photo.width}x{photo.height}",
        parse_mode="HTML"
    )

@router.message(F.document)
async def get_document_id(message: Message):
    if not _is_admin(message):
        return
    
    document = message.document
    await message.answer(
        f"📎 <b>Document file_id:</b>\n"
        f"<code>{document.file_id}</code>\n\n"
        f"📄 <b>File name:</b> {document.file_name or 'N/A'}\n"
        f"📊 <b>Size:</b> {document.file_size // 1024 if document.file_size else 0} KB\n"
        f"📝 <b>MIME type:</b> {document.mime_type or 'N/A'}",
        parse_mode="HTML"
    )

@router.message(Command("get_file_id"))
async def cmd_get_file_id(message: Message):
    if not _is_admin(message):
        return
    await message.answer(
        "📁 <b>Инструмент получения file_id</b>\n\n"
        "Пришлите любое из следующего:\n"
        "• 🎥 Видео\n"
        "• 🖼️ Фото\n" 
        "• 📎 Документ\n\n"
        "Я верну техническую информацию и file_id",
        parse_mode="HTML"
    )

@router.message(Command("weekly_stats"))
async def cmd_weekly_stats(message: Message, bot: Bot):
    if not _is_admin(message):
        return
        
    from ..services.weekly_stats import send_weekly_stats
    await send_weekly_stats(bot)
    await message.answer("📊 Статистика отправлена!")


@router.message(Command("test_birthdays"))
async def cmd_test_birthdays(message: Message, bot: Bot):
    await test_birthdays(message, bot)