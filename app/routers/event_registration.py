from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton

from ..states import Flow
from ..repositories.sqlite_repo import repo
from ..services.event_registration import process_event_registration, EVENT_CODE
from ..services.payments_qtex import create_qtex_payment

router = Router(name="event_registration")


@router.message(Command("event"))  # команду можешь переименовать / заменить на deep-link
async def start_event_registration(message: Message, state: FSMContext):
    """
    Точка входа в регистрацию на мероприятие.
    1) Проверяем, есть ли профиль агента и телефон.
    2) Проверяем, не зарегистрирован ли уже.
    3) Просим ввести промокод.
    """
    user_id = message.from_user.id

    agent = repo.get_agent(user_id)
    if not agent or not agent.get("phone"):
        await message.answer(
            "Чтобы зарегистрироваться на мероприятие, сначала заполните анкету: /start"
        )
        return

    existing = repo.get_event_registration(user_id=user_id, event_code=EVENT_CODE)
    if existing and existing.get("status") == "confirmed":
        await message.answer(
            "Вы уже зарегистрированы на мероприятие. "
            "На входе назовите свой номер телефона."
        )
        return

    await message.answer(
        "Если у вас есть промокод, введите его.\n"
        "Если промокода нет — просто отправьте любой символ (например, -)."
    )
    await state.set_state(Flow.event_promo)


@router.message(Flow.event_promo)
async def handle_event_promo(message: Message, state: FSMContext):
    """
    Обрабатываем промокод и либо:
    - регистрируем бесплатно,
    - либо создаём платёж и отдаём ссылку на оплату.
    """
    promo = (message.text or "").strip()
    is_free, _ = await process_event_registration(
        message=message,
        promo=promo,
        event_code=EVENT_CODE,
    )

    await state.clear()

    if is_free:
        await message.answer(
            "Вы зарегистрированы на мероприятие бесплатно по промокоду.\n"
            "На входе назовите номер телефона, указанный в анкете."
        )
        return

    # Платная регистрация — создаём платёж в QTex
    payment_url = await create_qtex_payment(
        user_id=message.from_user.id,
        event_code=EVENT_CODE,
    )

    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Оплатить участие", url=payment_url)]
        ]
    )

    await message.answer(
        "Для завершения регистрации оплатите участие по кнопке ниже.",
        reply_markup=kb,
    )
