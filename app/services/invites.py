import logging
from typing import Optional
from aiogram import Bot
from ..config import settings

logger = logging.getLogger(__name__)

async def create_single_use_invite(bot: Bot) -> Optional[str]:
    """
    Создаёт одноразовую инвайт-ссылку в канал.
    Требуется, чтобы бот был админом канала с правом приглашать.
    """
    try:
        link = await bot.create_chat_invite_link(
            chat_id=settings.CHANNEL_ID,
            name="Personal invite",
            member_limit=1
        )
        return link.invite_link
    except Exception:
        logger.exception("Invite creation failed")
        return None
