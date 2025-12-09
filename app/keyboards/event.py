# app/keyboards/event.py
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def kb_event_register() -> InlineKeyboardMarkup:
    """
    Кнопка под анонсом мероприятия: 'Зарегистрироваться'.
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Зарегистрироваться",
                    callback_data="event_register",
                )
            ]
        ]
    )


def kb_event_buy_ticket(payment_url: str) -> InlineKeyboardMarkup:
    """
    Кнопка 'Купить билет' с URL на оплату.
    ВАЖНО: InlineKeyboardMarkup + InlineKeyboardButton, НИЧЕГО БОЛЬШЕ.
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Купить билет",
                    url=payment_url,
                )
            ]
        ]
    )
