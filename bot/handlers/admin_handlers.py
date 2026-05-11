"""Хэндлеры админ-панели"""

import logging
from datetime import datetime
from html import escape

from aiogram import Router, F, types
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from bot.config import settings
from bot.database.crud import (
    get_all_channels,
    create_channel,
    delete_channel,
    get_all_giveaways,
    get_active_giveaway,
    get_giveaway,
    update_giveaway,
    get_valid_participants,
    get_user,
    get_channel_by_username,
)
from bot.services.giveaway import GiveawayService
from bot.keyboards import admin_kb
from bot.utils.cleanup import cleanup_message

logger = logging.getLogger(__name__)

router = Router()


# ==================== States ====================

class AddChannelState(StatesGroup):
    channel_username = State()


class CreateGiveawayState(StatesGroup):
    title = State()
    prize_pool = State()
    places = State()
    end_date = State()


class BroadcastState(StatesGroup):
    message = State()


# ==================== Filters ====================

async def is_admin(user_id: int) -> bool:
    """Проверка, является ли пользователь админом"""
    return user_id in settings.admin_ids_list


# ==================== Admin Commands ====================

@router.message(Command("admin"))
async def cmd_admin(message: types.Message):
    """Обработчик команды /admin"""
    user_id = message.from_user.id

    if not await is_admin(user_id):
        await message.answer(" У вас нет доступа к админ-панели")
        return

    await message.answer(
        "🔧 <b>Админ-панель</b>\n\nВыберите действие:",
        reply_markup=admin_kb.create_admin_main_keyboard(),
        parse_mode=ParseMode.HTML,
    )


@router.message(F.text == "🔧 Админка")
async def menu_admin(message: types.Message):
    """Обработчик кнопки 'Админка' из Reply Keyboard"""
    # Удаляем сообщение с нажатой кнопкой
    await cleanup_message(message)
    
    user_id = message.from_user.id

    if not await is_admin(user_id):
        await message.answer(" У вас нет доступа к админ-панели")
        return

    await message.answer(
        "🔧 <b>Админ-панель</b>\n\nВыберите действие:",
        reply_markup=admin_kb.create_admin_main_keyboard(),
        parse_mode=ParseMode.HTML,
    )


# ==================== Participants ====================

@router.callback_query(F.data == "admin_participants")
async def cb_admin_participants(callback: types.CallbackQuery):
    """Показать список участников"""
    if not await is_admin(callback.from_user.id):
        await callback.answer(" Нет доступа", show_alert=True)
        return
    
    giveaway = await get_active_giveaway()
    
    if not giveaway:
        await callback.answer("Нет активного розыгрыша", show_alert=True)
        return
    
    participants = await get_valid_participants(giveaway.id)
    
    if not participants:
        text = " Пока нет участников в розыгрыше"
    else:
        text = f"👥 <b>Участники розыгрыша</b> ({len(participants)} чел.)\n\n"

        # Показываем первых 10 участников
        for i, participant in enumerate(participants[:10], 1):
            user = await get_user(participant.user_id)
            username = (
                f"@{escape(user.username)}"
                if user and user.username
                else "Без username"
            )
            text += f"{i}. {username} (ID: {participant.user_id})\n"
        
        if len(participants) > 10:
            text += f"\n... и ещё {len(participants) - 10} участников"
    
    await callback.message.edit_text(
        text,
        reply_markup=admin_kb.create_participants_keyboard(
            page=0,
            has_next=len(participants) > 10
        ),
        parse_mode=ParseMode.HTML,
    )
    await callback.answer()


@router.callback_query(F.data == "admin_select_winners")
async def cb_admin_select_winners(callback: types.CallbackQuery):
    """Выбрать победителей"""
    if not await is_admin(callback.from_user.id):
        await callback.answer(" Нет доступа", show_alert=True)
        return
    
    giveaway = await get_active_giveaway()
    
    if not giveaway:
        await callback.answer("Нет активного розыгрыша", show_alert=True)
        return
    
    participants = await get_valid_participants(giveaway.id)
    
    if len(participants) < 2:
        await callback.answer(
            f"Недостаточно участников ({len(participants)}). Нужно минимум 2.",
            show_alert=True
        )
        return
    
    # Выбираем победителей
    num_winners = len(giveaway.places)
    winners = await GiveawayService.select_winners(giveaway.id, num_winners)
    
    # Распределяем призы
    results = await GiveawayService.distribute_prizes(winners, giveaway.places)
    
    # Формируем сообщение с результатами
    text = "🏆 <b>Победители розыгрыша!</b>\n\n"

    for result in results:
        user = await get_user(result["user_id"])
        username = (
            f"@{escape(user.username)}"
            if user and user.username
            else f"ID: {result['user_id']}"
        )
        text += f"🥇 {result['place']} место: {username} — {result['amount']}₽\n"

    text += f"\nВсего участников: {len(participants)}"

    await callback.message.edit(text, parse_mode=ParseMode.HTML)
    await callback.answer()


# ==================== Giveaways ====================

@router.callback_query(F.data == "admin_create_giveaway")
async def cb_admin_create_giveaway(callback: types.CallbackQuery, state: FSMContext):
    """Начать создание нового розыгрыша"""
    if not await is_admin(callback.from_user.id):
        await callback.answer(" Нет доступа", show_alert=True)
        return

    logger.info(f"Creating giveaway for user {callback.from_user.id}")
    await state.set_state(CreateGiveawayState.title)
    logger.info(f"State set to CreateGiveawayState.title for user {callback.from_user.id}")

    await callback.message.edit_text(
        "🎁 <b>Создание розыгрыша</b>\n\n"
        "Введите название розыгрыша:",
        reply_markup=admin_kb.create_back_to_admin_keyboard(),
        parse_mode=ParseMode.HTML,
    )
    await callback.answer()

# ==================== Create Giveaway Steps ====================

@router.message(CreateGiveawayState.title)
async def process_giveaway_title(message: types.Message, state: FSMContext):
    """Обрабатывает ввод названия розыгрыша"""
    logger.info(f"process_giveaway_title called: user={message.from_user.id}, text={message.text}")
    title = message.text.strip()
    await state.update_data(title=title)
    await message.answer(
        "Введите призовой фонд (число в ₽):",
        reply_markup=admin_kb.create_back_to_admin_keyboard(),
        parse_mode=ParseMode.HTML,
    )
    await state.set_state(CreateGiveawayState.prize_pool)

@router.message(CreateGiveawayState.prize_pool)
async def process_giveaway_prize_pool(message: types.Message, state: FSMContext):
    """Обрабатывает ввод призового фонда"""
    try:
        prize_pool = int(message.text.strip())
    except ValueError:
        await message.answer(" Призовой фонд должен быть числом. Попробуйте еще раз.")
        return
    await state.update_data(prize_pool=prize_pool)
    await message.answer(
        "Введите призовые места в виде списка сумм, разделенных запятыми.\n"
        "Пример: 3000,2000,1000",
        reply_markup=admin_kb.create_back_to_admin_keyboard(),
        parse_mode=ParseMode.HTML,
    )
    await state.set_state(CreateGiveawayState.places)

@router.message(CreateGiveawayState.places)
async def process_giveaway_places(message: types.Message, state: FSMContext):
    """Обрабатывает ввод призовых мест"""
    text = message.text.strip()
    try:
        amounts = [int(x.strip()) for x in text.split(",") if x.strip()]
        places = [{"place": i + 1, "amount": amt} for i, amt in enumerate(amounts)]
    except ValueError:
        await message.answer(" Введите числа, разделенные запятыми. Пример: 3000,2000,1000")
        return
    await state.update_data(places=places)
    await message.answer(
        "Введите дату окончания в формате ДД.MM.ГГГГ ЧЧ:ММ (например, 31.12.2026 23:59):",
        reply_markup=admin_kb.create_back_to_admin_keyboard(),
        parse_mode=ParseMode.HTML,
    )
    await state.set_state(CreateGiveawayState.end_date)

@router.message(CreateGiveawayState.end_date)
async def process_giveaway_end_date(message: types.Message, state: FSMContext):
    """Обрабатывает ввод даты окончания и создает розыгрыш"""
    from datetime import datetime

    text = message.text.strip()
    try:
        end_date = datetime.strptime(text, "%d.%m.%Y %H:%M")
    except ValueError:
        await message.answer(" Неверный формат даты. Используйте ДД.MM.ГГГГ ЧЧ:ММ")
        return
    data = await state.get_data()
    title = data.get("title")
    prize_pool = data.get("prize_pool")
    places = data.get("places")
    start_date = datetime.now()
    # Создаём розыгрыш
    giveaway = await GiveawayService.create_new_giveaway(
        title=title,
        prize_pool=prize_pool,
        places=places,
        start_date=start_date,
        end_date=end_date,
        is_active=False,
    )
    await message.answer(
        f"✅ Розыгрыш <b>{escape(title)}</b> создан!\n"
        f"Призовой фонд: {prize_pool}₽\n"
        f"Кол-во мест: {len(places)}\n"
        f"Окончание: {end_date.strftime('%d.%m.%Y %H:%M')}",
        reply_markup=admin_kb.create_admin_main_keyboard(),
        parse_mode=ParseMode.HTML,
    )
    await state.clear()

@router.callback_query(F.data == "admin_giveaways")
async def cb_admin_giveaways(callback: types.CallbackQuery):
    """Показать список розыгрышей"""
    if not await is_admin(callback.from_user.id):
        await callback.answer(" Нет доступа", show_alert=True)
        return
    
    giveaways = await get_all_giveaways()
    
    if not giveaways:
        text = " Розыгрышей пока нет"
    else:
        text = "🎁 <b>Розыгрыши</b>\n\n"
        for gw in giveaways:
            status = "🟢 Активен" if gw.is_active else "🔴 Завершён"
            text += f"• {escape(gw.title)} — {status}\n"
    
    giveaways_data = [
        {"id": gw.id, "title": gw.title, "is_active": gw.is_active}
        for gw in giveaways
    ]
    
    await callback.message.edit_text(
        text,
        reply_markup=admin_kb.create_giveaways_keyboard(giveaways_data),
        parse_mode=ParseMode.HTML,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_giveaway_"))
async def cb_admin_giveaway(callback: types.CallbackQuery):
    """Управление конкретным розыгрышем"""
    if not await is_admin(callback.from_user.id):
        await callback.answer(" Нет доступа", show_alert=True)
        return
    
    giveaway_id = int(callback.data.split("_")[-1])
    giveaway = await get_giveaway(giveaway_id)
    
    if not giveaway:
        await callback.answer("Розыгрыш не найден", show_alert=True)
        return
    
    text = (
        f"🎁 <b>{escape(giveaway.title)}</b>\n\n"
        f"Призовой фонд: {giveaway.prize_pool}₽\n"
        f"Статус: {'🟢 Активен' if giveaway.is_active else '🔴 Завершён'}\n"
        f"Начало: {giveaway.start_date.strftime('%d.%m.%Y %H:%M')}\n"
        f"Окончание: {giveaway.end_date.strftime('%d.%m.%Y %H:%M')}"
    )
    
    await callback.message.edit_text(
        text,
        reply_markup=admin_kb.create_giveaway_management_keyboard(
            giveaway_id, giveaway.is_active
        ),
        parse_mode=ParseMode.HTML,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_activate_giveaway_"))
async def cb_admin_activate_giveaway(callback: types.CallbackQuery):
    """Активировать розыгрыш"""
    if not await is_admin(callback.from_user.id):
        await callback.answer(" Нет доступа", show_alert=True)
        return
    
    giveaway_id = int(callback.data.split("_")[-1])
    
    # Деактивируем все остальные розыгрыши
    all_giveaways = await get_all_giveaways()
    for gw in all_giveaways:
        if gw.id != giveaway_id and gw.is_active:
            await update_giveaway(gw.id, is_active=False)
    
    # Активируем выбранный
    await GiveawayService.activate_giveaway(giveaway_id)
    
    await callback.answer("✅ Розыгрыш активирован!", show_alert=True)
    await cb_admin_giveaway(callback)


@router.callback_query(F.data.startswith("admin_finish_giveaway_"))
async def cb_admin_finish_giveaway(callback: types.CallbackQuery):
    """Завершить розыгрыш и выбрать победителей"""
    if not await is_admin(callback.from_user.id):
        await callback.answer(" Нет доступа", show_alert=True)
        return
    
    giveaway_id = int(callback.data.split("_")[-1])
    giveaway = await get_giveaway(giveaway_id)
    
    if not giveaway:
        await callback.answer("Розыгрыш не найден", show_alert=True)
        return
    
    participants = await get_valid_participants(giveaway_id)
    
    if len(participants) < 2:
        await callback.answer(
            f"Недостаточно участников ({len(participants)}). Нужно минимум 2.",
            show_alert=True
        )
        return
    
    # Выбираем победителей
    num_winners = len(giveaway.places)
    winners = await GiveawayService.select_winners(giveaway_id, num_winners)
    
    # Распределяем призы
    results = await GiveawayService.distribute_prizes(winners, giveaway.places)
    
    # Завершаем розыгрыш
    await GiveawayService.finish_giveaway(giveaway_id)
    
    # Формируем сообщение с результатами
    text = "🏆 <b>Победители розыгрыша!</b>\n\n"

    for result in results:
        user = await get_user(result["user_id"])
        username = (
            f"@{escape(user.username)}"
            if user and user.username
            else f"ID: {result['user_id']}"
        )
        text += f"🥇 {result['place']} место: {username} — {result['amount']}₽\n"

    text += f"\nВсего участников: {len(participants)}"

    await callback.message.edit_text(text, parse_mode=ParseMode.HTML)
    await callback.answer("✅ Розыгрыш завершен!")


# ==================== Channels ====================

@router.callback_query(F.data == "admin_channels")
async def cb_admin_channels(callback: types.CallbackQuery):
    """Показать список каналов"""
    if not await is_admin(callback.from_user.id):
        await callback.answer(" Нет доступа", show_alert=True)
        return
    
    channels = await get_all_channels()
    
    if not channels:
        text = " Каналов пока нет"
    else:
        text = "📢 <b>Каналы для подписки</b>\n\n"
        for ch in channels:
            line = escape(ch.channel_title or ch.channel_username or "")
            text += f"• {line}\n"
    
    channels_data = [
        {"id": ch.id, "username": ch.channel_username, "title": ch.channel_title}
        for ch in channels
    ]
    
    await callback.message.edit_text(
        text,
        reply_markup=admin_kb.create_channels_keyboard(channels_data),
        parse_mode=ParseMode.HTML,
    )
    await callback.answer()


@router.callback_query(F.data == "admin_add_channel")
async def cb_admin_add_channel(callback: types.CallbackQuery, state: FSMContext):
    """Добавить канал"""
    if not await is_admin(callback.from_user.id):
        await callback.answer(" Нет доступа", show_alert=True)
        return
    
    await callback.message.edit_text(
        "📢 <b>Добавление канала</b>\n\n"
        "Отправьте username канала.\n"
        "Пример: <code>@my_channel</code>",
        parse_mode=ParseMode.HTML,
    )
    await state.set_state(AddChannelState.channel_username)
    await callback.answer()


@router.message(AddChannelState.channel_username)
async def process_add_channel(message: types.Message, state: FSMContext):
    """Обработка добавления канала"""
    if not await is_admin(message.from_user.id):
        return
    
    username = message.text.strip()
    
    if not username.startswith('@'):
        username = '@' + username
    
    try:
        # Проверяем, существует ли уже такой канал
        existing = await get_channel_by_username(username)
        if existing:
            await message.answer(" Такой канал уже добавлен")
            await state.clear()
            return
        
        # Получаем информацию о канале
        chat = await message.bot.get_chat(username)
        title = chat.title
        
        # Добавляем канал в БД
        await create_channel(username, title)
        
        await message.answer(
            f"✅ Канал <b>{escape(title)}</b> добавлен!",
            parse_mode=ParseMode.HTML,
        )
    except Exception as e:
        await message.answer(f" Ошибка: {e}")
    
    await state.clear()


@router.callback_query(F.data.startswith("admin_delete_channel_"))
async def cb_admin_delete_channel(callback: types.CallbackQuery):
    """Удалить канал"""
    if not await is_admin(callback.from_user.id):
        await callback.answer(" Нет доступа", show_alert=True)
        return
    
    channel_id = int(callback.data.split("_")[-1])
    
    success = await delete_channel(channel_id)
    
    if success:
        await callback.answer("✅ Канал удалён")
        await cb_admin_channels(callback)
    else:
        await callback.answer(" Ошибка при удалении", show_alert=True)


# ==================== Back ====================

@router.callback_query(F.data == "admin_back")
async def cb_admin_back(callback: types.CallbackQuery, state: FSMContext):
    """Вернуться в админ-панель"""
    if not await is_admin(callback.from_user.id):
        await callback.answer(" Нет доступа", show_alert=True)
        return

    await state.clear()
    await callback.message.edit_text(
        "🔧 <b>Админ-панель</b>\n\nВыберите действие:",
        reply_markup=admin_kb.create_admin_main_keyboard(),
        parse_mode=ParseMode.HTML,
    )
    await callback.answer()