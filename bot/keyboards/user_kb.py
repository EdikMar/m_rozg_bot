"""Клавиатуры для пользователей"""

from typing import List, Optional
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder


def create_main_reply_keyboard(is_admin: bool = False) -> ReplyKeyboardMarkup:
    """
    Создать Reply Keyboard с главным меню

    Args:
        is_admin: Является ли пользователь админом
    """
    builder = ReplyKeyboardBuilder()

    builder.button(text="🏠 Главное меню")
    builder.button(text="ℹ️ Инфо")

    if is_admin:
        builder.button(text="🔧 Админка")

    builder.adjust(2)

    return builder.as_markup(resize_keyboard=True)


def create_start_keyboard(is_registered: bool = False) -> InlineKeyboardMarkup:
    """
    Создать клавиатуру для главного сообщения

    Args:
        is_registered: Зарегистрирован ли пользователь в розыгрыше
    """
    builder = InlineKeyboardBuilder()

    if is_registered:
        builder.button(
            text="✅ Зарегистрировано",
            callback_data="already_registered"
        )
    else:
        builder.button(
            text="🎁 Участвовать",
            callback_data="participate"
        )

    return builder.as_markup()


def create_channels_keyboard(channels: List[dict]) -> InlineKeyboardMarkup:
    """
    Создать клавиатуру со списком каналов для подписки
    
    Args:
        channels: Список каналов [{"id": 1, "title": "Channel Name", "username": "@channel"}, ...]
    """
    builder = InlineKeyboardBuilder()
    
    for channel in channels:
        # Ссылка на канал
        username = channel.get('username', '')
        if not username.startswith('@'):
            username = f'@{username}'
        
        builder.button(
            text=f"📢 {channel.get('title', 'Канал')}",
            url=f"https://t.me/{username.lstrip('@')}"
        )
    
    # Кнопка "Готово"
    builder.button(
        text="✅ Готово",
        callback_data="subscriptions_ready"
    )
    
    builder.adjust(1)  # Каждая кнопка в отдельном ряду
    
    return builder.as_markup()


def create_back_to_main_keyboard() -> InlineKeyboardMarkup:
    """Создать клавиатуру с кнопкой Назад"""
    builder = InlineKeyboardBuilder()
    
    builder.button(
        text="🔙 Назад",
        callback_data="back_to_main"
    )
    
    return builder.as_markup()


def create_participation_status_keyboard(is_valid: bool) -> InlineKeyboardMarkup:
    """
    Создать клавиатуру для статуса участия
    
    Args:
        is_valid: Валиден ли участник
    """
    builder = InlineKeyboardBuilder()
    
    if not is_valid:
        builder.button(
            text="🔄 Проверить снова",
            callback_data="check_subscriptions"
        )
    
    builder.button(
        text="🏠 Главное меню",
        callback_data="back_to_main"
    )
    
    return builder.as_markup()


def create_empty_keyboard() -> InlineKeyboardMarkup:
    """Создать пустую клавиатуру (для удаления кнопок)"""
    return InlineKeyboardMarkup(inline_keyboard=[])
