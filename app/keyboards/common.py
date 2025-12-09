from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def kb_next(label: str = "Далее ➡️") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=label, callback_data="next")]]
    )

def kb_start_quiz() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="Пройти мини-тест ✅", callback_data="start_quiz")]]
    )

def kb_retry_quiz() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="Попробовать ещё раз 🔁", callback_data="start_quiz")]]
    )
