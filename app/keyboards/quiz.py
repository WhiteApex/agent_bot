from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from typing import List

def kb_answers(options: List[str]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=o, callback_data=f"ans:{i}")]
                         for i, o in enumerate(options)]
    )
