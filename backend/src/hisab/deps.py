"""FastAPI dependencies: initData auth + user upsert + RLS-scoped DB session."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from hisab.config import get_settings
from hisab.db import get_session_factory
from hisab.errors import ApiError
from hisab.models import User
from hisab.security.init_data import (
    InitData,
    InitDataError,
    TelegramUser,
    verify_init_data,
)
from hisab.services.onboarding import bootstrap_user


@dataclass
class CurrentUser:
    user: User
    is_new: bool


async def current_init_data(authorization: str = Header(...)) -> InitData:
    if not authorization.lower().startswith("tma "):
        raise ApiError(401, "UNAUTHORIZED", "missing or malformed Authorization header")
    raw = authorization[4:].strip()
    settings = get_settings()
    try:
        return verify_init_data(
            raw,
            settings.bot_token,
            max_age_sec=settings.init_data_ttl_sec,
        )
    except InitDataError as exc:
        msg = str(exc)
        code = "INIT_DATA_EXPIRED" if "expired" in msg else "UNAUTHORIZED"
        raise ApiError(401, code, msg) from exc


async def _set_app_user_id(session: AsyncSession, user_id: str) -> None:
    await session.execute(
        text("SELECT set_config('app.user_id', :uid, true)").bindparams(uid=user_id)
    )


async def _upsert_user(session: AsyncSession, tg: TelegramUser) -> CurrentUser:
    existing = await session.scalar(select(User).where(User.tg_id == tg.id))
    if existing is not None:
        await _set_app_user_id(session, str(existing.id))
        changed = False
        for field, value in (
            ("first_name", tg.first_name),
            ("last_name", tg.last_name),
            ("tg_username", tg.username),
            ("language_code", tg.language_code),
            ("is_premium", tg.is_premium),
        ):
            if value is not None and getattr(existing, field) != value:
                setattr(existing, field, value)
                changed = True
        if changed:
            await session.flush()
        return CurrentUser(user=existing, is_new=False)

    user = User(
        tg_id=tg.id,
        first_name=tg.first_name,
        last_name=tg.last_name,
        tg_username=tg.username,
        language_code=tg.language_code or "ru",
        is_premium=tg.is_premium,
    )
    session.add(user)
    await session.flush()
    # Scope the session for RLS before bootstrap inserts owned rows.
    await _set_app_user_id(session, str(user.id))
    await bootstrap_user(session, user)
    return CurrentUser(user=user, is_new=True)


async def authed_session(
    init_data: InitData = Depends(current_init_data),
) -> AsyncIterator[tuple[AsyncSession, CurrentUser]]:
    """Yield (session, current_user) with `app.user_id` set for RLS."""
    factory = get_session_factory()
    async with factory() as session:
        try:
            cu = await _upsert_user(session, init_data.user)
            # `_upsert_user` already set `app.user_id` for RLS.
            yield session, cu
            await session.commit()
        except Exception:
            await session.rollback()
            raise


AuthedSession = Annotated[tuple[AsyncSession, CurrentUser], Depends(authed_session)]
