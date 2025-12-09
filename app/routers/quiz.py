# app/routers/quiz.py
from aiogram import Router, F, Bot
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from ..states import Flow
from ..texts import QUIZ, SUCCESS_MOTIVATION, RETRY_MSG
from ..keyboards.common import kb_retry_quiz
from ..keyboards.quiz import kb_answers
from ..repositories.sqlite_repo import repo
from ..services.invites import create_single_use_invite

router = Router(name="quiz")


async def _send_quiz_question(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    idx = data.get("quiz_index", 0)

    if idx >= len(QUIZ):
        errors = data.get("quiz_errors", 0)
        if errors == 0:
            # помечаем прохождение
            repo.mark_passed(message.from_user.id)
            await message.answer(SUCCESS_MOTIVATION)

            # создаём одноразовое приглашение через ПЕРЕДАННЫЙ bot
            invite = await create_single_use_invite(bot)
            if invite:
                await message.answer(
                    "🎉 <b>Поздравляем с вступлением в Shilo Partners!</b>\n\n"
                    f"Ваша персональная ссылка для вступления в закрытый канал:\n{invite}\n\n"
                    "⚠️ Ссылка активна для одного вступления",
                    parse_mode="HTML",
                )
            else:
                await message.answer("Не удалось создать приглашение. Пожалуйста, попробуйте позже.")

            await state.clear()
        else:
            await message.answer(RETRY_MSG, reply_markup=kb_retry_quiz())
        return

    q = QUIZ[idx]
    await message.answer(q.text, reply_markup=kb_answers(q.options))
    await state.set_state(Flow.quiz_index)


@router.callback_query(F.data == "start_quiz")
async def start_quiz(cq: CallbackQuery, state: FSMContext, bot: Bot):
    await cq.answer()
    await state.update_data(quiz_index=0, quiz_errors=0)
    await _send_quiz_question(cq.message, state, bot)


@router.callback_query(F.data.startswith("ans:"))
async def on_answer(cq: CallbackQuery, state: FSMContext, bot: Bot):
    data = await state.get_data()
    idx = data.get("quiz_index", 0)
    if idx >= len(QUIZ):
        await cq.answer()
        return

    q = QUIZ[idx]
    try:
        selected = int(cq.data.split(":")[1])
    except Exception:
        await cq.answer("Некорректный ответ", show_alert=True)
        return

    errors = data.get("quiz_errors", 0)

    if selected == q.correct_index:
        await cq.answer("Верно ✅")
    else:
        await cq.answer(f"Неверно ❌\nПравильный: {q.options[q.correct_index]}", show_alert=True)
        errors += 1

    await state.update_data(quiz_index=idx + 1, quiz_errors=errors)
    await _send_quiz_question(cq.message, state, bot)


@router.callback_query(F.data == "retry_quiz")
async def retry_quiz(cq: CallbackQuery, state: FSMContext, bot: Bot):
    await cq.answer()
    await state.update_data(quiz_index=0, quiz_errors=0)
    await _send_quiz_question(cq.message, state, bot)
