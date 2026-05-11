"""Клавиатуры для админ-панели"""

from typing import List, Optional
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder


def create_admin_main_keyboard() -> InlineKeyboardMarkup:
    """Создать главную клавиатуру админ-панели"""
    builder = InlineKeyboardBuilder()
    
    builder.button(
        text="👥 Участники",
        callback_data="admin_participants"
    )
    builder.button(
        text="🎁 Розыгрыши",
        callback_data="admin_giveaways"
    )
    builder.button(
        text="📢 Каналы",
        callback_data="admin_channels"
    )
    builder.button(
        text="📨 Рассылка",
        callback_data="admin_broadcast"
    )
    
    builder.adjust(2)
    
    return builder.as_markup()


def create_participants_keyboard(page: int = 0, has_next: bool = False) -> InlineKeyboardMarkup:
    """
    Создать клавиатуру для списка участников
    
    Args:
        page: Текущая страница
        has_next: Есть ли следующая страница
    """
    builder = InlineKeyboardBuilder()
    
    # Кнопка выбора победителей
    builder.button(
        text="🏆 Выбрать победителей",
        callback_data="admin_select_winners"
    )
    
    # Пагинация
    nav_buttons = []
    
    if page > 0:
        nav_buttons.append(
            InlineKeyboardButton(text="⬅️ Назад", callback_data=f"admin_participants_page_{page-1}")
        )
    
    if has_next:
        nav_buttons.append(
            InlineKeyboardButton(text="Вперёд ➡️", callback_data=f"admin_participants_page_{page+1}")
        )
    
    if nav_buttons:
        builder.row(*nav_buttons)
    
    # Кнопка назад в админку
    builder.button(
        text="🔙 В админку",
        callback_data="admin_back"
    )
    
    return builder.as_markup()


def create_giveaways_keyboard(giveaways: List[dict]) -> InlineKeyboardMarkup:
    """
    Создать клавиатуру со списком розыгрышей
    
    Args:
        giveaways: Список розыгрышей [{"id": 1, "title": "...", "is_active": true}, ...]
    """
    builder = InlineKeyboardBuilder()
    
    for giveaway in giveaways:
        status = "🟢" if giveaway.get('is_active') else "🔴"
        builder.button(
            text=f"{status} {giveaway.get('title', 'Розыгрыш')}",
            callback_data=f"admin_giveaway_{giveaway.get('id')}"
        )
    
    builder.button(
        text="➕ Создать розыгрыш",
        callback_data="admin_create_giveaway"
    )
    
    builder.button(
        text="🔙 В админку",
        callback_data="admin_back"
    )
    
    builder.adjust(1)
    
    return builder.as_markup()


def create_giveaway_management_keyboard(giveaway_id: int, is_active: bool) -> InlineKeyboardMarkup:
    """
    Создать клавиатуру управления розыгрышем
    
    Args:
        giveaway_id: ID розыгрыша
        is_active: Активен ли розыгрыш
    """
    builder = InlineKeyboardBuilder()
    
    if is_active:
        builder.button(
            text="🏆 Завершить и выбрать победителей",
            callback_data=f"admin_finish_giveaway_{giveaway_id}"
        )
    else:
        builder.button(
            text="▶️ Активировать",
            callback_data=f"admin_activate_giveaway_{giveaway_id}"
        )
    
    builder.button(
        text="✏️ Редактировать",
        callback_data=f"admin_edit_giveaway_{giveaway_id}"
    )
    
    builder.button(
        text="🔙 Назад",
        callback_data="admin_giveaways"
    )
    
    return builder.as_markup()


def create_channels_keyboard(channels: List[dict]) -> InlineKeyboardMarkup:
    """
    Создать клавиатуру управления каналами
    
    Args:
        channels: Список каналов [{"id": 1, "username": "@channel", "title": "..."}, ...]
    """
    builder = InlineKeyboardBuilder()
    
    for channel in channels:
        builder.button(
            text=f"❌ {channel.get('title', channel.get('username'))}",
            callback_data=f"admin_delete_channel_{channel.get('id')}"
        )
    
    builder.button(
        text="➕ Добавить канал",
        callback_data="admin_add_channel"
    )
    
    builder.button(
        text="🔙 В админку",
        callback_data="admin_back"
    )
    
    builder.adjust(1)
    
    return builder.as_markup()


def create_broadcast_keyboard() -> InlineKeyboardMarkup:
    """Создать клавиатуру для рассылки"""
    builder = InlineKeyboardBuilder()
    
    builder.button(
        text="❌ Отмена",
        callback_data="admin_back"
    )
    
    return builder.as_markup()


def create_back_to_admin_keyboard() -> InlineKeyboardMarkup:
    """Создать клавиатуру с кнопкой Назад в админку"""
    builder = InlineKeyboardBuilder()
    
    builder.button(
        text="🔙 В админку",
        callback_data="admin_back"
    )
    
    return builder.as_markup()
