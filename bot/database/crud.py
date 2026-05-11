"""CRUD через Supabase PostgREST (SUPABASE_URL + SUPABASE_KEY)."""

from __future__ import annotations

import asyncio
from datetime import datetime
from functools import partial
from typing import Any, Callable, Dict, List, Optional, TypeVar

from supabase import Client, create_client

from bot.config import settings
from bot.database.models import Channel, Giveaway, Participant, User

T = TypeVar("T")


def _iso(val: Any) -> Any:
    if isinstance(val, datetime):
        return val.isoformat()
    return val


def _serialize_patch(kwargs: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in kwargs.items():
        if k == "places" and isinstance(v, list):
            out[k] = v
            continue
        if k == "subscribed_channels" and isinstance(v, list):
            out[k] = v
            continue
        out[k] = _iso(v)
    return out


class Database:
    """Держатель клиента Supabase."""

    def __init__(self) -> None:
        self.client: Optional[Client] = None

    def connect(self) -> None:
        url = settings.SUPABASE_URL.strip().rstrip("/")
        key = settings.SUPABASE_KEY.strip()
        if not url or not key:
            raise ValueError("Задайте SUPABASE_URL и SUPABASE_KEY в .env.")
        self.client = create_client(url, key)

    async def close(self) -> None:
        self.client = None


db = Database()


def _client() -> Client:
    if db.client is None:
        raise RuntimeError("Supabase не инициализирован — вызовите db.connect() при старте.")
    return db.client


async def _run(sync_fn: Callable[[], T]) -> T:
    return await asyncio.to_thread(sync_fn)


# ==================== User ====================


def _get_user_sync(user_id: int) -> Optional[User]:
    r = _client().table("users").select("*").eq("id", user_id).limit(1).execute()
    if not r.data:
        return None
    return User.model_validate(r.data[0])


def _create_user_sync(user_id: int, username: Optional[str], first_name: Optional[str]) -> User:
    row = {"id": user_id, "username": username, "first_name": first_name}
    r = (
        _client()
        .table("users")
        .upsert(row, on_conflict="id")
        .select("*")
        .execute()
    )
    if not r.data:
        raise RuntimeError("Supabase не вернул строку после upsert пользователя.")
    return User.model_validate(r.data[0])


def _update_user_sync(user_id: int, **kwargs: Any) -> Optional[User]:
    if not kwargs:
        return _get_user_sync(user_id)
    patch = _serialize_patch(kwargs)
    r = (
        _client()
        .table("users")
        .update(patch)
        .eq("id", user_id)
        .select("*")
        .execute()
    )
    if not r.data:
        return None
    return User.model_validate(r.data[0])


async def get_user(user_id: int) -> Optional[User]:
    return await _run(partial(_get_user_sync, user_id))


async def create_user(user_id: int, username: Optional[str], first_name: Optional[str]) -> User:
    return await _run(partial(_create_user_sync, user_id, username, first_name))


async def update_user(user_id: int, **kwargs: Any) -> Optional[User]:
    return await _run(partial(_update_user_sync, user_id, **kwargs))


# ==================== Channel ====================


def _get_all_channels_sync() -> List[Channel]:
    r = _client().table("channels").select("*").order("id").execute()
    return [Channel.model_validate(row) for row in (r.data or [])]


def _get_channel_by_username_sync(channel_username: str) -> Optional[Channel]:
    r = (
        _client()
        .table("channels")
        .select("*")
        .eq("channel_username", channel_username)
        .limit(1)
        .execute()
    )
    if not r.data:
        return None
    return Channel.model_validate(r.data[0])


def _create_channel_sync(channel_username: str, channel_title: Optional[str]) -> Channel:
    row = {"channel_username": channel_username, "channel_title": channel_title}
    r = _client().table("channels").insert(row).select("*").execute()
    if not r.data:
        raise RuntimeError("Supabase не вернул строку после insert канала.")
    return Channel.model_validate(r.data[0])


def _delete_channel_sync(channel_id: int) -> bool:
    r = (
        _client()
        .table("channels")
        .delete()
        .eq("id", channel_id)
        .select("id")
        .execute()
    )
    return bool(r.data)


async def get_all_channels() -> List[Channel]:
    return await _run(_get_all_channels_sync)


async def get_channel_by_username(channel_username: str) -> Optional[Channel]:
    return await _run(partial(_get_channel_by_username_sync, channel_username))


async def create_channel(channel_username: str, channel_title: Optional[str] = None) -> Channel:
    return await _run(partial(_create_channel_sync, channel_username, channel_title))


async def delete_channel(channel_id: int) -> bool:
    return await _run(partial(_delete_channel_sync, channel_id))


# ==================== Giveaway ====================


def _get_active_giveaway_sync() -> Optional[Giveaway]:
    r = (
        _client()
        .table("giveaways")
        .select("*")
        .eq("is_active", True)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    if not r.data:
        return None
    return Giveaway.model_validate(r.data[0])


def _get_giveaway_sync(giveaway_id: int) -> Optional[Giveaway]:
    r = _client().table("giveaways").select("*").eq("id", giveaway_id).limit(1).execute()
    if not r.data:
        return None
    return Giveaway.model_validate(r.data[0])


def _create_giveaway_sync(
    title: str,
    prize_pool: int,
    places: List[Dict[str, Any]],
    start_date: datetime,
    end_date: datetime,
    is_active: bool,
) -> Giveaway:
    row = {
        "title": title,
        "prize_pool": prize_pool,
        "places": places,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "is_active": is_active,
    }
    r = _client().table("giveaways").insert(row).select("*").execute()
    if not r.data:
        raise RuntimeError("Supabase не вернул строку после insert розыгрыша.")
    return Giveaway.model_validate(r.data[0])


def _update_giveaway_sync(giveaway_id: int, **kwargs: Any) -> Optional[Giveaway]:
    if not kwargs:
        return _get_giveaway_sync(giveaway_id)
    patch = _serialize_patch(kwargs)
    r = (
        _client()
        .table("giveaways")
        .update(patch)
        .eq("id", giveaway_id)
        .select("*")
        .execute()
    )
    if not r.data:
        return None
    return Giveaway.model_validate(r.data[0])


def _get_all_giveaways_sync() -> List[Giveaway]:
    r = _client().table("giveaways").select("*").order("created_at", desc=True).execute()
    return [Giveaway.model_validate(row) for row in (r.data or [])]


async def get_active_giveaway() -> Optional[Giveaway]:
    return await _run(_get_active_giveaway_sync)


async def get_giveaway(giveaway_id: int) -> Optional[Giveaway]:
    return await _run(partial(_get_giveaway_sync, giveaway_id))


async def create_giveaway(
    title: str,
    prize_pool: int,
    places: List[Dict[str, Any]],
    start_date: datetime,
    end_date: datetime,
    is_active: bool = False,
) -> Giveaway:
    return await _run(
        partial(
            _create_giveaway_sync,
            title,
            prize_pool,
            places,
            start_date,
            end_date,
            is_active,
        )
    )


async def update_giveaway(giveaway_id: int, **kwargs: Any) -> Optional[Giveaway]:
    return await _run(partial(_update_giveaway_sync, giveaway_id, **kwargs))


async def get_all_giveaways() -> List[Giveaway]:
    return await _run(_get_all_giveaways_sync)


# ==================== Participant ====================


def _get_participant_sync(user_id: int, giveaway_id: int) -> Optional[Participant]:
    r = (
        _client()
        .table("participants")
        .select("*")
        .eq("user_id", user_id)
        .eq("giveaway_id", giveaway_id)
        .limit(1)
        .execute()
    )
    if not r.data:
        return None
    return Participant.model_validate(r.data[0])


def _create_participant_sync(
    user_id: int,
    giveaway_id: int,
    subscribed_channels: List[int],
    is_valid: bool,
) -> Participant:
    row = {
        "user_id": user_id,
        "giveaway_id": giveaway_id,
        "subscribed_channels": subscribed_channels,
        "is_valid": is_valid,
    }
    r = _client().table("participants").insert(row).select("*").execute()
    if not r.data:
        raise RuntimeError("Supabase не вернул строку после insert участника.")
    return Participant.model_validate(r.data[0])


def _update_participant_sync(participant_id: int, **kwargs: Any) -> Optional[Participant]:
    if not kwargs:
        r = (
            _client().table("participants").select("*").eq("id", participant_id).limit(1).execute()
        )
        if not r.data:
            return None
        return Participant.model_validate(r.data[0])
    patch = _serialize_patch(kwargs)
    r = (
        _client()
        .table("participants")
        .update(patch)
        .eq("id", participant_id)
        .select("*")
        .execute()
    )
    if not r.data:
        return None
    return Participant.model_validate(r.data[0])


def _get_valid_participants_sync(giveaway_id: int) -> List[Participant]:
    r = (
        _client()
        .table("participants")
        .select("*")
        .eq("giveaway_id", giveaway_id)
        .eq("is_valid", True)
        .execute()
    )
    return [Participant.model_validate(row) for row in (r.data or [])]


def _get_all_active_participants_sync() -> List[Participant]:
    active = _get_active_giveaway_sync()
    if not active:
        return []
    r = (
        _client()
        .table("participants")
        .select("*")
        .eq("giveaway_id", active.id)
        .eq("is_valid", True)
        .execute()
    )
    return [Participant.model_validate(row) for row in (r.data or [])]


def _exclude_participant_sync(participant_id: int) -> bool:
    r = (
        _client()
        .table("participants")
        .update({"is_valid": False})
        .eq("id", participant_id)
        .select("id")
        .execute()
    )
    return bool(r.data)


def _get_user_participations_sync(user_id: int) -> List[Participant]:
    r = _client().table("participants").select("*").eq("user_id", user_id).execute()
    return [Participant.model_validate(row) for row in (r.data or [])]


def _get_participants_count_sync(giveaway_id: int) -> int:
    r = (
        _client()
        .table("participants")
        .select("id", count="exact")
        .eq("giveaway_id", giveaway_id)
        .eq("is_valid", True)
        .execute()
    )
    return r.count if r.count is not None else 0


def _delete_participants_by_giveaway_sync(giveaway_id: int) -> bool:
    r = (
        _client()
        .table("participants")
        .delete()
        .eq("giveaway_id", giveaway_id)
        .execute()
    )
    return True


async def get_participant(user_id: int, giveaway_id: int) -> Optional[Participant]:
    return await _run(partial(_get_participant_sync, user_id, giveaway_id))


async def create_participant(
    user_id: int,
    giveaway_id: int,
    subscribed_channels: Optional[List[int]] = None,
    is_valid: bool = True,
) -> Participant:
    subs = subscribed_channels if subscribed_channels is not None else []
    return await _run(partial(_create_participant_sync, user_id, giveaway_id, subs, is_valid))


async def update_participant(participant_id: int, **kwargs: Any) -> Optional[Participant]:
    return await _run(partial(_update_participant_sync, participant_id, **kwargs))


async def get_valid_participants(giveaway_id: int) -> List[Participant]:
    return await _run(partial(_get_valid_participants_sync, giveaway_id))


async def get_all_active_participants() -> List[Participant]:
    return await _run(_get_all_active_participants_sync)


async def exclude_participant(participant_id: int) -> bool:
    return await _run(partial(_exclude_participant_sync, participant_id))


async def get_user_participations(user_id: int) -> List[Participant]:
    return await _run(partial(_get_user_participations_sync, user_id))


async def get_participants_count(giveaway_id: int) -> int:
    return await _run(partial(_get_participants_count_sync, giveaway_id))


async def delete_participants_by_giveaway(giveaway_id: int) -> bool:
    return await _run(partial(_delete_participants_by_giveaway_sync, giveaway_id))

