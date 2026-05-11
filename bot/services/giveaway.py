"""Сервис для управления розыгрышами"""

import random
from typing import List, Dict
from datetime import datetime

from bot.database.models import Participant, Giveaway
from bot.database.crud import (
    get_valid_participants,
    get_active_giveaway,
    update_giveaway,
    create_giveaway as crud_create_giveaway,
    delete_participants_by_giveaway
)


class GiveawayService:
    """Сервис для управления розыгрышами"""
    
    @staticmethod
    async def select_winners(
        giveaway_id: int, 
        num_winners: int
    ) -> List[Participant]:
        """
        Случайным образом выбрать победителей из числа валидных участников
        
        Args:
            giveaway_id: ID розыгрыша
            num_winners: Количество победителей
        
        Returns:
            Список участников-победителей
        """
        participants = await get_valid_participants(giveaway_id)
        
        if len(participants) <= num_winners:
            # Если участников меньше или равно количеству призов, возвращаем всех
            return participants
        
        # Случайный выбор победителей
        winners = random.sample(participants, num_winners)
        return winners
    
    @staticmethod
    async def distribute_prizes(
        winners: List[Participant], 
        places: List[Dict]
    ) -> List[Dict]:
        """
        Распределить призы между победителями
        
        Args:
            winners: Список победителей
            places: Конфигурация призовых мест [{"place": 1, "amount": 3000}, ...]
        
        Returns:
            Список результатов [{"user_id": 123, "place": 1, "amount": 3000}, ...]
        """
        results = []
        
        # Перемешиваем победителей для случайного распределения мест
        shuffled_winners = winners.copy()
        random.shuffle(shuffled_winners)
        
        for i, winner in enumerate(shuffled_winners):
            if i < len(places):
                place_info = places[i]
                results.append({
                    "user_id": winner.user_id,
                    "place": place_info.get("place", i + 1),
                    "amount": place_info.get("amount", 0)
                })
        
        return results
    
    @staticmethod
    async def finish_giveaway(giveaway_id: int) -> bool:
        """
        Завершить розыгрыш и очистить участников
        
        Args:
            giveaway_id: ID розыгрыша
        
        Returns:
            True если успешно
        """
        # Сначала очищаем участников
        await delete_participants_by_giveaway(giveaway_id)
        
        # Затем деактивируем розыгрыш
        giveaway = await update_giveaway(giveaway_id, is_active=False)
        return giveaway is not None
    
    @staticmethod
    async def create_new_giveaway(
        title: str,
        prize_pool: int,
        places: List[Dict],
        start_date: datetime,
        end_date: datetime,
        is_active: bool = False
    ) -> Giveaway:
        """
        Создать новый розыгрыш
        
        Args:
            title: Название розыгрыша
            prize_pool: Общий призовой фонд
            places: Конфигурация призовых мест
            start_date: Дата начала
            end_date: Дата окончания
            is_active: Активен ли сразу
        
        Returns:
            Созданный объект Giveaway
        """
        giveaway = await crud_create_giveaway(
            title=title,
            prize_pool=prize_pool,
            places=list(places),
            start_date=start_date,
            end_date=end_date,
            is_active=is_active,
        )
        return giveaway
    
    @staticmethod
    async def activate_giveaway(giveaway_id: int) -> bool:
        """
        Активировать розыгрыш
        
        Args:
            giveaway_id: ID розыгрыша
        
        Returns:
            True если успешно
        """
        giveaway = await update_giveaway(giveaway_id, is_active=True)
        return giveaway is not None
    
    @staticmethod
    def calculate_total_prizes(places: List[Dict]) -> int:
        """
        Подсчитать общую сумму призов
        
        Args:
            places: Конфигурация призовых мест
        
        Returns:
            Общая сумма
        """
        return sum(place.get("amount", 0) for place in places)
