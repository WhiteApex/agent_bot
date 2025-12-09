# app/main.py
import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.storage.memory import MemoryStorage

from .db_migrations import apply_migrations

from app.config import settings
from app.logging_config import setup_logging
from app.routers import (
    start_router,
    quiz_router,
    profile_router,
    admin_router,
    errors_router,
    event_flow_router,
)

from app.admin_db_upload import router as admin_db_router
from app.services.weekly_stats import schedule_weekly_stats
from app.services.birthdays import schedule_birthdays
from app.services.backups import schedule_backups

from app.agents_commands import agents_router

logger = logging.getLogger(__name__)

def build_dp() -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())

    dp.include_router(errors_router)
    dp.include_router(admin_router)
    dp.include_router(start_router)
    dp.include_router(quiz_router)
    dp.include_router(profile_router)
    dp.include_router(event_flow_router)
    dp.include_router(admin_db_router)

    return dp

async def main():
    apply_migrations()
    setup_logging()
    logger.info("Starting bot...")

    bot = Bot(
        token=settings.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )

    try:
        await bot.delete_webhook(drop_pending_updates=True)
        logger.info("Webhook deleted (if existed). Using long polling.")
    except Exception as e:
        logger.warning("Failed to delete webhook: %s", e)

    me = await bot.get_me()
    logger.info("Authorized as @%s (id=%s)", me.username, me.id)

    dp = build_dp()

    asyncio.create_task(schedule_weekly_stats(bot))
    asyncio.create_task(schedule_birthdays(bot))   # 👈 запускаем ваш планировщик
    asyncio.create_task(schedule_backups(bot))

    logger.info("Dispatcher built. Starting polling...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
