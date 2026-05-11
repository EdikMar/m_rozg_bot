"""Утилиты для очистки сообщений"""

import logging
from aiogram import types
from aiogram.exceptions import TelegramAPIError

logger = logging.getLogger(__name__)


async def cleanup_message(message: types.Message) -> None:
    """
    Безопасно удалить сообщение
    
    Args:
        message: Сообщение для удаления
    """
    try:
        await message.delete()
    except TelegramAPIError as e:
        logger.debug(f"Не удалось удалить сообщение: {e}")