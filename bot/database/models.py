"""Домены строк таблицы Supabase (PostgREST)."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class User(BaseModel):
    """Пользователь Telegram."""

    model_config = ConfigDict(extra="ignore")

    id: int
    username: Optional[str] = None
    first_name: Optional[str] = None
    registered_at: Optional[datetime] = None
    is_active: bool = True


class Channel(BaseModel):
    """Канал для обязательной подписки."""

    model_config = ConfigDict(extra="ignore")

    id: int
    channel_username: str
    channel_title: Optional[str] = None
    created_at: Optional[datetime] = None


class Giveaway(BaseModel):
    """Розыгрыш."""

    model_config = ConfigDict(extra="ignore")

    id: int
    title: str
    prize_pool: int
    places: List[Dict[str, Any]] = Field(default_factory=list)
    start_date: datetime
    end_date: datetime
    is_active: bool = False
    created_at: Optional[datetime] = None

    @field_validator("places", mode="before")
    @classmethod
    def _places_as_list(cls, v: Any) -> List[Dict[str, Any]]:
        if v is None:
            return []
        if isinstance(v, list):
            return v
        return []


class Participant(BaseModel):
    """Участник розыгрыша."""

    model_config = ConfigDict(extra="ignore")

    id: int
    user_id: int
    giveaway_id: int
    subscribed_channels: List[int] = Field(default_factory=list)
    registered_at: Optional[datetime] = None
    is_valid: bool = True

    @field_validator("subscribed_channels", mode="before")
    @classmethod
    def _subs_as_list(cls, v: Any) -> List[int]:
        if v is None:
            return []
        return v

