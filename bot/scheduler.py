"""Планировщик задач для периодических проверок"""

import logging
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.schedulers.base import SchedulerNotRunningError

from bot.database.crud import (
    get_all_active_participants, 
    get_all_channels,
    exclude_participant,
    get_user
)
from bot.services.subscription import SubscriptionService
from aiogram import Bot

logger = logging.getLogger(__name__)


class Scheduler:
    """Класс планировщика задач"""
    
    def __init__(self, bot: Bot):
        self.bot = bot
        self.scheduler = AsyncIOScheduler()
        self.subscription_service = SubscriptionService(bot)
    
    async def check_subscriptions_job(self):
        """
        Периодическая проверка подписок участников.
        Исключает отписавшихся из розыгрыша.
        """
        logger.info("Запуск периодической проверки подписок...")
        
        participants = await get_all_active_participants()
        channels = await get_all_channels()
        
        if not participants:
            logger.info("Нет активных участников для проверки")
            return
        
        excluded_count = 0
        
        for participant in participants:
            missing_channels = []
            
            for channel in channels:
                is_subscribed = await self.subscription_service.is_subscribed(
                    participant.user_id,
                    channel.channel_username
                )
                
                if not is_subscribed:
                    missing_channels.append(channel.channel_username)
            
            if missing_channels:
                # Исключаем участника
                await exclude_participant(participant.id)
                excluded_count += 1
                
                # Уведомляем пользователя
                try:
                    channels_text = ", ".join(missing_channels)
                    await self.bot.send_message(
                        participant.user_id,
                        f"❌ Вы отписались от каналов: {channels_text}\n\n"
                        f"Вы были исключены из розыгрыша.\n"
                        f"Вы можете вернуться, если снова подпишетесь на все каналы."
                    )
                    logger.info(f"Участник {participant.user_id} исключён из розыгрыша")
                except Exception as e:
                    logger.error(f"Не удалось отправить уведомление {participant.user_id}: {e}")
        
        logger.info(f"Проверка завершена. Исключено участников: {excluded_count}")
    
    def start(self):
        """Запустить планировщик"""
        # Добавляем задачу проверки каждые 30 минут
        self.scheduler.add_job(
            self.check_subscriptions_job,
            trigger='interval',
            minutes=30,
            id='check_subscriptions',
            name='Периодическая проверка подписок',
            replace_existing=True
        )
        
        self.scheduler.start()
        logger.info("Планировщик запущен. Проверка подписок каждые 30 минут.")
    
    def stop(self):
        """Остановить планировщик"""
        try:
            self.scheduler.shutdown()
            logger.info("Планировщик остановлен")
        except SchedulerNotRunningError:
            logger.info("Планировщик не был запущен")
