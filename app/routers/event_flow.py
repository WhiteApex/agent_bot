# app/routers/event_flow.py
from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from ..states import Flow
from ..config import settings

from ..services.event_db import upsert_event_registration
from ..services.qtickets import build_payment_url
from ..keyboards.event import kb_event_buy_ticket


router = Router(name="event_flow")

EVENT_PRICE_TEXT = "Мероприятие стоит 1999 ₽."


def is_valid_promo(promo: str) -> bool:
    """
    Проверка промокода 'особенный' с допущением ошибок:
    - регистр не важен
    - пробелы игнорируем
    - принимаем 'особенный' и 'особеный'
    """
    if not promo:
        return False

    normalized = promo.strip().replace(" ", "").lower()

    valid_forms = {
        "особенный",  # правильно
        "особеный",   # частая ошибка с одной "н"
    }

    return normalized in valid_forms


@router.callback_query(F.data == "event_register")
async def on_event_register(cq: CallbackQuery, state: FSMContext) -> None:
    """
    Нажали на кнопку 'Зарегистрироваться' под анонсом.

    Логика:
    - сразу пишем в БД status=0 (в процессе / без оплаты)
    - спрашиваем промокод
    """
    user_id = cq.from_user.id

    # Фиксируем факт, что человек дошёл до регистрации
    upsert_event_registration(user_id=user_id, status=0, promo_code=None)

    await state.set_state(Flow.event_promo)

    await cq.message.answer(
        f"{EVENT_PRICE_TEXT}\n\n"
        "Если у вас есть промокод — введите его одним сообщением.\n"
        "Если промокода нет или он не подойдёт — я предложу вам купить билет.",
    )
    await cq.answer()


@router.message(Flow.event_promo)
async def handle_event_promo(message: Message, state: FSMContext) -> None:
    """
    Обработка промокода.

    - Если промокод верный → статус=2 (бесплатно по промокоду), без оплаты.
    - Если промокода нет / неверный → статус остаётся 0, даём кнопку 'Купить билет'
      со ссылкой на покупку через Qtickets.
    """
    user_id = message.from_user.id
    promo = (message.text or "").strip()

    # 1. Верный промокод → регистрируем бесплатно
    if is_valid_promo(promo):
        # человек уже был записан со status=0 при клике "Зарегистрироваться"
        # обновляем его запись как "по промокоду"
        upsert_event_registration(user_id=user_id, status=2, promo_code=promo)
        await state.clear()
        await message.answer(
            "Промокод принят ✅\n"
            "Вы зарегистрированы на мероприятие бесплатно."
        )
        return

    # 2. Неверный промокод → человек остаётся в статусе 0 (начал регистрацию),
    #    предлагаем оплату билета через Qtickets
    await state.clear()

    # строим персональную ссылку на покупку билета (с utm и tg_user_id внутри)
    #payment_url = await build_payment_url(user_id) - временно используем МиниПриложение qticket

    payment_url = "https://t.me/QticketsBuyBot/buy?startapp=203015"
    await message.answer(
        "Промокод неверный или не найден.\n\n"
        "Вы можете купить билет, нажав на кнопку ниже\n\n"
        "А также можете оплатить наличными на мероприятии",
        reply_markup=kb_event_buy_ticket(payment_url),
    )
