"""Хэндлеры пользователей"""

import logging
from aiogram import Router, F, types
from aiogram.exceptions import TelegramNetworkError, TelegramAPIError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext

from bot.config import settings
from bot.database.crud import (
    get_user, create_user, get_active_giveaway,
    get_participant, create_participant, get_all_channels,
    get_participants_count
)
from bot.services.subscription import SubscriptionService
from bot.keyboards import user_kb
from bot.utils.cleanup import cleanup_message

logger = logging.getLogger(__name__)

router = Router()


def safe_send_message(message: types.Message, text: str, **kwargs):
    """Безопасная отправка сообщения с обработкой сетевых ошибок"""
    try:
        return message.answer(text, **kwargs)
    except TelegramNetworkError as e:
        logger.error(f"Сетевая ошибка при отправке сообщения: {e}")
        return None
    except TelegramAPIError as e:
        logger.error(f"Ошибка Telegram API: {e}")
        return None


@router.message(Command("start"))
async def cmd_start(message: types.Message):
    """Обработчик команды /start"""
    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name

    user = await get_user(user_id)
    if not user:
        await create_user(user_id, username, first_name)
        logger.info(f"Новый пользователь: {user_id} (@{username})")

    giveaway = await get_active_giveaway()
    is_admin = user_id in settings.admin_ids_list

    logger.info(f"Start command from user {user_id}, is_admin={is_admin}")

    if not giveaway:
        await safe_send_message(
            message,
            "👋 Сейчас нет активных розыгрышей.\n\nСледите за обновлениями!",
            reply_markup=user_kb.create_main_reply_keyboard(is_admin)
        )
        logger.info("Sent start message (no giveaway) with reply keyboard")
        return

    is_registered = False
    participant = await get_participant(user_id, giveaway.id)
    if participant and participant.is_valid:
        is_registered = True

    # Получаем количество участников
    participants_count = await get_participants_count(giveaway.id)

    places_text = "\n".join([
        f"{i+1} место: {place.get('amount', 0)}₽"
        for i, place in enumerate(giveaway.places)
    ])

    if is_registered:
        text = (
            f"🎁 **{giveaway.title}**\n\n"
            f"💰 Призовой фонд: **{giveaway.prize_pool}₽**\n\n"
            f"🏆 Призовые места:\n{places_text}\n\n"
            f"👥 Участников: **{participants_count}**\n\n"
            f"⏰ До окончания: {giveaway.end_date.strftime('%d.%m.%Y %H:%M')}\n\n"
            f"✅ **Вы уже зарегистрированы в розыгрыше!**"
        )
    else:
        text = (
            f"🎁 **{giveaway.title}**\n\n"
            f"💰 Призовой фонд: **{giveaway.prize_pool}₽**\n\n"
            f"🏆 Призовые места:\n{places_text}\n\n"
            f"👥 Участников: **{participants_count}**\n\n"
            f"⏰ До окончания: {giveaway.end_date.strftime('%d.%m.%Y %H:%M')}\n\n"
            f"Нажмите кнопку ниже, чтобы участвовать!"
        )

    await safe_send_message(
        message,
        text,
        reply_markup=user_kb.create_start_keyboard(is_registered),
        parse_mode="Markdown"
    )
    
    # Отправляем Reply Keyboard для навигации
    await safe_send_message(
        message,
        "📱 Используйте кнопки ниже для навигации:",
        reply_markup=user_kb.create_main_reply_keyboard(is_admin)
    )


@router.callback_query(F.data == "participate")
async def cb_participate(callback: types.CallbackQuery, state: FSMContext):
    """Обработчик нажатия кнопки Участвовать"""
    user_id = callback.from_user.id
    
    # Проверяем активный розыгрыш
    giveaway = await get_active_giveaway()
    if not giveaway:
        await callback.answer("Розыгрыш не активен", show_alert=True)
        return
    
    # Получаем все каналы
    channels = await get_all_channels()
    
    if not channels:
        await callback.answer("Нет каналов для подписки", show_alert=True)
        return
    
    # Сохраняем состояние
    await state.update_data(giveaway_id=giveaway.id)
    
    # Формируем список каналов для отображения
    channels_data = [
        {"id": ch.id, "title": ch.channel_title or ch.channel_username, "username": ch.channel_username}
        for ch in channels
    ]
    
    text = (
        " **Для участия в розыгрыше необходимо подписаться на каналы:**\n\n"
        "Подпишитесь на все каналы и нажмите кнопку «Готово»"
    )
    
    await callback.message.edit_text(
        text,
        reply_markup=user_kb.create_channels_keyboard(channels_data),
        parse_mode="Markdown"
    )
    await callback.answer()


@router.callback_query(F.data == "subscriptions_ready")
async def cb_subscriptions_ready(callback: types.CallbackQuery, state: FSMContext):
    """Обработчик нажатия кнопки Готово"""
    user_id = callback.from_user.id
    
    # Получаем данные из состояния
    data = await state.get_data()
    giveaway_id = data.get("giveaway_id")
    
    if not giveaway_id:
        giveaway = await get_active_giveaway()
        if not giveaway:
            await callback.answer("Розыгрыш не активен", show_alert=True)
            return
        giveaway_id = giveaway.id
    
    # Создаем сервис проверки подписок
    subscription_service = SubscriptionService(callback.bot)
    
    # Проверяем подписки
    all_subscribed, missing_channels = await subscription_service.validate_and_update_participant(
        user_id, giveaway_id
    )
    
    if all_subscribed:
        # Проверяем, есть ли уже участник
        participant = await get_participant(user_id, giveaway_id)
        
        if not participant:
            # Создаем нового участника
            channels = await get_all_channels()
            await create_participant(
                user_id=user_id,
                giveaway_id=giveaway_id,
                subscribed_channels=[ch.id for ch in channels],
                is_valid=True
            )
        
        text = (
            "✅ **Вы успешно зарегистрированы в розыгрыше!**\n\n"
            "Желаем удачи! 🍀\n\n"
            "Не отписывайтесь от каналов до подведения итогов."
        )
        
        await callback.message.edit_text(
            text,
            reply_markup=user_kb.create_participation_status_keyboard(True),
            parse_mode="Markdown"
        )
    else:
        # Формируем список неподписанных каналов
        missing_text = "\n".join([
            f"• {ch.channel_username}"
            for ch in missing_channels
        ])
        
        text = (
            " **Вы подписаны не на все каналы!**\n\n"
            f"Необходимо подписаться на:\n{missing_text}\n\n"
            "Подпишитесь и нажмите «Готово» снова."
        )
        
        channels_data = [
            {"id": ch.id, "title": ch.channel_title or ch.channel_username, "username": ch.channel_username}
            for ch in missing_channels
        ]
        
        await callback.message.edit_text(
            text,
            reply_markup=user_kb.create_channels_keyboard(channels_data),
            parse_mode="Markdown"
        )
    
    await callback.answer()


@router.callback_query(F.data == "check_subscriptions")
async def cb_check_subscriptions(callback: types.CallbackQuery, state: FSMContext):
    """Повторная проверка подписок"""
    user_id = callback.from_user.id
    
    giveaway = await get_active_giveaway()
    if not giveaway:
        await callback.answer("Розыгрыш не активен", show_alert=True)
        return
    
    # Перенаправляем на проверку
    await cb_subscriptions_ready(callback, state)


@router.callback_query(F.data == "back_to_main")
async def cb_back_to_main(callback: types.CallbackQuery):
    """Возврат к главному сообщению"""
    user_id = callback.from_user.id

    giveaway = await get_active_giveaway()

    if not giveaway:
        await callback.message.edit_text(
            "👋 Сейчас нет активных розыгрышей."
        )
        return

    is_registered = False
    participant = await get_participant(user_id, giveaway.id)
    if participant and participant.is_valid:
        is_registered = True

    # Получаем количество участников
    participants_count = await get_participants_count(giveaway.id)

    places_text = "\n".join([
        f"{i+1} место: {place.get('amount', 0)}₽"
        for i, place in enumerate(giveaway.places)
    ])

    if is_registered:
        text = (
            f"🎁 **{giveaway.title}**\n\n"
            f"💰 Призовой фонд: **{giveaway.prize_pool}₽**\n\n"
            f"🏆 Призовые места:\n{places_text}\n\n"
            f"👥 Участников: **{participants_count}**\n\n"
            f"⏰ До окончания: {giveaway.end_date.strftime('%d.%m.%Y %H:%M')}\n\n"
            f"✅ **Вы уже зарегистрированы в розыгрыше!**"
        )
    else:
        text = (
            f"🎁 **{giveaway.title}**\n\n"
            f"💰 Призовой фонд: **{giveaway.prize_pool}₽**\n\n"
            f"🏆 Призовые места:\n{places_text}\n\n"
            f"👥 Участников: **{participants_count}**\n\n"
            f"⏰ До окончания: {giveaway.end_date.strftime('%d.%m.%Y %H:%M')}\n\n"
            f"Нажмите кнопку ниже, чтобы участвовать!"
        )

    await callback.message.edit_text(
        text,
        reply_markup=user_kb.create_start_keyboard(is_registered),
        parse_mode="Markdown"
    )
    await callback.answer()


@router.callback_query(F.data == "already_registered")
async def cb_already_registered(callback: types.CallbackQuery):
    """Обработчик нажатия кнопки 'Зарегистрировано'"""
    await callback.answer("Вы уже зарегистрированы в розыгрыше!", show_alert=True)


# ==================== Обработчики Reply Keyboard (меню) ====================

@router.message(F.text == "🏠 Главное меню")
async def menu_main(message: types.Message):
    """Обработчик кнопки 'Главное меню' - возвращает к основному сообщению розыгрыша"""
    # Удаляем сообщение с нажатой кнопкой
    await cleanup_message(message)
    
    user_id = message.from_user.id
    giveaway = await get_active_giveaway()

    if not giveaway:
        await safe_send_message(
            message,
            "👋 Сейчас нет активных розыгрышей.\n\nСледите за обновлениями!"
        )
        return

    is_registered = False
    participant = await get_participant(user_id, giveaway.id)
    if participant and participant.is_valid:
        is_registered = True

    # Получаем количество участников
    participants_count = await get_participants_count(giveaway.id)

    places_text = "\n".join([
        f"{i+1} место: {place.get('amount', 0)}₽"
        for i, place in enumerate(giveaway.places)
    ])

    if is_registered:
        text = (
            f"🎁 **{giveaway.title}**\n\n"
            f"💰 Призовой фонд: **{giveaway.prize_pool}₽**\n\n"
            f" Призовые места:\n{places_text}\n\n"
            f"👥 Участников: **{participants_count}**\n\n"
            f"⏰ До окончания: {giveaway.end_date.strftime('%d.%m.%Y %H:%M')}\n\n"
            f"✅ **Вы уже зарегистрированы в розыгрыше!**"
        )
    else:
        text = (
            f"🎁 **{giveaway.title}**\n\n"
            f"💰 Призовой фонд: **{giveaway.prize_pool}₽**\n\n"
            f"🏆 Призовые места:\n{places_text}\n\n"
            f"👥 Участников: **{participants_count}**\n\n"
            f"⏰ До окончания: {giveaway.end_date.strftime('%d.%m.%Y %H:%M')}\n\n"
            f"Нажмите кнопку ниже, чтобы участвовать!"
        )

    await safe_send_message(
        message,
        text,
        reply_markup=user_kb.create_start_keyboard(is_registered),
        parse_mode="Markdown"
    )


@router.message(F.text == "ℹ️ Инфо")
async def menu_info(message: types.Message):
    """Обработчик кнопки 'Инфо' - информация о боте и правилах"""
    # Удаляем сообщение с нажатой кнопкой
    await cleanup_message(message)
    
    giveaway = await get_active_giveaway()

    text = (
        "ℹ️ <b>О боте для розыгрышей</b>\n\n"
        "Этот бот позволяет участвовать в розыгрышах призов.\n\n"
        "<b>Как участвовать:</b>\n"
        "1️⃣ Нажмите /start или '🏠 Главное меню'\n"
        "2️ Подпишитесь на все указанные каналы\n"
        "3️⃣ Нажмите 'Готово' для проверки подписок\n"
        "4️⃣ Дождитесь результатов!\n\n"
        "<b>Важно:</b>\n"
        "• Не отписывайтесь от каналов до подведения итогов\n"
        "• При отписке вы будете исключены из розыгрыша\n"
        "• Результаты будут объявлены после окончания розыгрыша\n"
    )

    if giveaway:
        text += (
            f"\n<b>Текущий розыгрыш:</b>\n"
            f"🎁 {giveaway.title}\n"
            f"💰 Призовой фонд: {giveaway.prize_pool}₽\n"
            f"⏰ Окончание: {giveaway.end_date.strftime('%d.%m.%Y %H:%M')}\n"
        )
    else:
        text += "\n Сейчас нет активных розыгрышей."

    await safe_send_message(
        message,
        text,
        parse_mode="HTML"
    )