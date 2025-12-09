# app/services/qtickets.py
"""
Интеграция с Qtickets:
- построение ссылки на покупку билета
- обработка вебхука 'заказ оплачен' и отметка оплаты в БД
"""

from typing import Any, Dict, Mapping, Optional
import httpx

from ..config import settings
from .event_db import upsert_event_registration

BASE_API_URL = "https://qtickets.ru/api/rest/v1"

# кэшируем site_url мероприятия, чтобы не дёргать API на каждый клик
_EVENT_SITE_URL_CACHE: Optional[str] = None


async def _fetch_event_site_url() -> str:
    """
    1 раз тянем из Qtickets site_url для EVENT_ID.
    В поле data.site_url лежит посадочная страница мероприятия. :contentReference[oaicite:0]{index=0}
    """
    global _EVENT_SITE_URL_CACHE
    if _EVENT_SITE_URL_CACHE:
        return _EVENT_SITE_URL_CACHE

    if not settings.QTICKETS_EVENT_ID:
        raise RuntimeError("QTICKETS_EVENT_ID is not set in settings")

    if not settings.QTICKETS_API_TOKEN:
        raise RuntimeError("QTICKETS_API_TOKEN is not set in settings")

    headers = {
        "Accept": "application/json",
        "Cache-Control": "no-cache",
        "Content-Type": "application/json",
        "Authorization": f"Bearer {settings.QTICKETS_API_TOKEN}",
    }

    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.get(
            f"{BASE_API_URL}/events/{settings.QTICKETS_EVENT_ID}",
            headers=headers,
        )
        resp.raise_for_status()
        payload = resp.json()

    site_url = (payload.get("data", {}).get("site_url") or "").rstrip("/")
    if not site_url:
        raise RuntimeError("Qtickets /events/{id} returned no data.site_url")

    _EVENT_SITE_URL_CACHE = site_url
    return site_url


async def build_payment_url(tg_user_id: int) -> str:
    """
    Собирает ссылку на покупку билета.

    Логика:
    - Берём site_url мероприятия из Qtickets.
    - Вешаем UTM-метки, в utm_content кладём tg_user_id.
      Qtickets сохраняет utm в заказе и шлёт их в вебхуке. :contentReference[oaicite:1]{index=1}
    """
    base = await _fetch_event_site_url()

    # Можно настроить свои utm_* как хочешь
    return (
        f"{base}"
        f"?utm_source=bot"
        f"&utm_medium=telegram"
        f"&utm_campaign=event"
        f"&utm_content={tg_user_id}"
    )


def handle_qtickets_webhook(
    headers: Mapping[str, str],
    body: Dict[str, Any],
) -> Optional[int]:
    """
    Обработка вебхука Qtickets.

    Ожидаем:
    - X-Model-Name: Order
    - X-Event-Type: payed
    - в body.utm.utmc_content (или похожем) лежит tg_user_id, который мы туда положили через utm_content.

    Возвращает user_id, для которого проставили оплату, либо None,
    если webhook нам не интересен (другой тип события/модель).
    """
    model = headers.get("X-Model-Name")
    event_type = headers.get("X-Event-Type")

    # Нас интересуют только оплаченные заказы
    if model != "Order" or event_type != "payed":
        return None

    # В теле вебхука Qtickets отдаёт utm-метки, которые были в ссылке заказа :contentReference[oaicite:2]{index=2}
    utm = body.get("utm")

    tg_id_str: Optional[str] = None

    # Вариант 1: utm как dict {'source':..., 'medium':..., 'campaign':..., 'content': '123456789'}
    if isinstance(utm, dict):
        tg_id_str = utm.get("content") or utm.get("utm_content")

    # Вариант 2: utm как массив словарей
    elif isinstance(utm, list):
        for item in utm:
            name = item.get("name") or item.get("key")
            if name in ("utm_content", "content"):
                tg_id_str = item.get("value")
                break

    if not tg_id_str:
        # В вебхук не попала наша utm_content — ничего не делаем
        return None

    try:
        tg_id = int(tg_id_str)
    except (TypeError, ValueError):
        return None

    # Помечаем в нашей БД, что пользователь оплатил (status=1)
    upsert_event_registration(user_id=tg_id, status=1, promo_code=None)
    return tg_id
