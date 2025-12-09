import asyncio
import logging
from datetime import datetime, timedelta
from aiogram import Bot
from ..repositories.sqlite_repo import repo
from ..config import settings

logger = logging.getLogger(__name__)

async def send_weekly_stats(bot: Bot):
    """Отправка недельной статистики админам"""
    try:
        # Получаем статистику
        all_time = repo.get_all_time_stats()
        monthly = repo.get_monthly_stats()
        weekly = repo.get_weekly_stats()
        
        # Формируем сообщение
        message = "📊 <b>Статистика за неделю</b>\n\n"
        message += f"<b>Всего прошло через бота:</b> {all_time} чел.\n"
        message += f"<b>За текущий месяц:</b> {monthly} чел.\n\n"
        
        message += "<b>За эту неделю:</b>\n"
        if weekly:
            total_week = sum(weekly.values())
            message += f"<b>Всего за неделю:</b> {total_week} чел.\n\n"
            
            for day, count in weekly.items():
                message += f"• {day}: {count} чел.\n"
        else:
            message += "• На этой неделе пока нет данных\n"
        
        message += f"\n📅 Отчет сформирован: {datetime.now().strftime('%d.%m.%Y %H:%M')}"
        
        # Отправляем всем админам
        for admin_id in settings.all_admin_ids:
            try:
                await bot.send_message(admin_id, message, parse_mode="HTML")
            except Exception as e:
                logger.error(f"Не удалось отправить статистику админу {admin_id}: {e}")
                
    except Exception as e:
        logger.error(f"Ошибка при формировании статистики: {e}")

async def schedule_weekly_stats(bot: Bot):
    """Планировщик отправки статистики по понедельникам в 9:00"""
    while True:
        now = datetime.now()
        
        # Проверяем, понедельник ли сегодня и время 9:00
        if now.weekday() == 0 and now.hour == 9 and now.minute == 0:
            await send_weekly_stats(bot)
            # Ждем 24 часа чтобы не отправлять несколько раз в один день
            await asyncio.sleep(3600 * 24)
        else:
            # Проверяем каждую минуту
            await asyncio.sleep(60)