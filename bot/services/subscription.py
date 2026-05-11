"""Сервис для проверки подписок на каналы"""

from typing import List, Tuple
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest

from bot.database.models import Channel
from bot.database.crud import get_all_channels, get_participant, update_participant


class SubscriptionService:
    """Сервис для проверки и управления подписками"""
    
    def __init__(self, bot: Bot):
        self.bot = bot
    
    async def is_subscribed(self, user_id: int, channel_username: str) -> bool:
        """
        Проверить, подписан ли пользователь на канал
        
        Args:
            user_id: Telegram ID пользователя
            channel_username: Username канала (с @ или без)
        
        Returns:
            True если подписан, False иначе
        """
        try:
            # Нормализуем username (добавляем @ если нет)
            if not channel_username.startswith('@'):
                channel_username = '@' + channel_username
            
            member = await self.bot.get_chat_member(
                chat_id=channel_username,
                user_id=user_id
            )
            
            # Проверяем статус участника
            return member.status in ['member', 'administrator', 'creator']
        
        except TelegramBadRequest as e:
            # Пользователь не найден в канале или бот не имеет доступа
            return False
        except Exception as e:
            # Логирование ошибки
            print(f"Error checking subscription for user {user_id} in {channel_username}: {e}")
            return False
    
    async def check_all_subscriptions(
        self, 
        user_id: int, 
        channels: List[Channel]
    ) -> Tuple[bool, List[Channel]]:
        """
        Проверить подписку на все каналы
        
        Args:
            user_id: Telegram ID пользователя
            channels: Список каналов для проверки
        
        Returns:
            Tuple[все_подписки_ок, список_неподписанных_каналов]
        """
        missing_channels = []
        
        for channel in channels:
            if not await self.is_subscribed(user_id, channel.channel_username):
                missing_channels.append(channel)
        
        return len(missing_channels) == 0, missing_channels
    
    async def get_missing_channels(
        self, 
        user_id: int
    ) -> List[Channel]:
        """
        Получить список каналов, на которые пользователь не подписан
        
        Args:
            user_id: Telegram ID пользователя
        
        Returns:
            Список неподписанных каналов
        """
        channels = await get_all_channels()
        _, missing = await self.check_all_subscriptions(user_id, channels)
        return missing
    
    async def validate_and_update_participant(
        self, 
        user_id: int, 
        giveaway_id: int
    ) -> Tuple[bool, List[Channel]]:
        """
        Проверить подписки и обновить статус участника
        
        Args:
            user_id: Telegram ID пользователя
            giveaway_id: ID розыгрыша
        
        Returns:
            Tuple[валиден_ли_участник, список_проблемных_каналов]
        """
        channels = await get_all_channels()
        all_subscribed, missing = await self.check_all_subscriptions(user_id, channels)
        
        participant = await get_participant(user_id, giveaway_id)
        
        if participant:
            # Обновляем список подписанных каналов
            subscribed_ids = [
                ch.id for ch in channels 
                if ch.id not in [m.id for m in missing]
            ]
            await update_participant(
                participant.id,
                subscribed_channels=subscribed_ids,
                is_valid=all_subscribed
            )
        
        return all_subscribed, missing
