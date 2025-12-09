from typing import Tuple, Optional
from aiogram.types import Message

from ..repositories.sqlite_repo import repo

PROMO_CODE = "особенный"
EVENT_CODE = "main_event"  # можно переопределить при вызове, если нужно несколько мероприятий


async def process_event_registration(
    message: Message,
    promo: Optional[str] = None,
    event_code: str = EVENT_CODE,
) -> Tuple[bool, Optional[str]]:
    """
    Основная бизнес-логика регистрации на мероприятие.

    Возвращает:
    - is_free: зарегистрирован ли пользователь бесплатно
    - payment_url: ссылка на оплату (если не бесплатно), сейчас всегда None
      (создание платежа вынесено наружу).
    """
    user_id = message.from_user.id

    # 1. Уже есть регистрация?
    existing = repo.get_event_registration(user_id=user_id, event_code=event_code)
    if existing and existing.get("status") == "confirmed":
        # Уже подтверждённая регистрация, ничего не делаем
        return bool(existing.get("is_free")), None

    # 2. Нужен профиль агента с телефоном
    agent = repo.get_agent(user_id)
    if not agent or not agent.get("phone"):
        # Сюда лучше не попадать — вызывающая сторона должна отправить в анкету
        raise RuntimeError("Agent profile with phone is required before event registration")

    phone = agent["phone"]

    # 3. Промокод — только при первой регистрации
    promo = (promo.lower() or "").strip().upper()
    can_use_promo = not existing  # если записи ещё нет, можно пытаться применить промокод

    if can_use_promo and promo == PROMO_CODE:
        # Бесплатная регистрация
        repo.create_event_registration(
            user_id=user_id,
            phone=phone,
            event_code=event_code,
            is_free=True,
            promo_used=True,
            status="confirmed",
        )
        return True, None

    # 4. Платная регистрация — создаём запись как pending, платеж делаем снаружи
    repo.create_event_registration(
        user_id=user_id,
        phone=phone,
        event_code=event_code,
        is_free=False,
        promo_used=False,
        status="pending",
    )

    return False, None
