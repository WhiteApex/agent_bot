# Realtor Training Bot (Shilo Development)

## Быстрый старт
1. Установите зависимости:
   ```bash
   python -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Скопируйте `.env.example` в `.env` и заполните значения.
3. Добавьте бота админом в канал с правом приглашать.
4. Запускайте:
   ```bash
   python -m app.main
   ```

## Где править контент
- Онбординг и тексты: `app/texts.py`
- Вопросы теста: список `QUIZ` в `app/texts.py`
  ```python
  from app.models import QuizQ
  QUIZ.append(QuizQ("Текст", ["A", "B", "C"], correct_index=0))
  ```

## Команды
- `/stats` — краткая статистика.
- `/broadcast <текст>` — рассылка всем, кто прошёл тест (только для ADMIN_CHAT_ID).
- `/reset` — сброс состояния диалога текущего пользователя.

## Заметки по продакшену
- Память — процессная. Для персистентности замените `MemoryRepo` на SQLite/Redis.
- Можно добавить валидацию телефона, антиспам и вебхуки.
