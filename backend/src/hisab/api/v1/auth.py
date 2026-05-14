from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import func, select
from sqlalchemy.orm.attributes import flag_modified

from hisab.deps import AuthedSession
from hisab.models import Account
from hisab.schemas import AuthMeResponse, UserRead, UserSettingsUpdate

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me", response_model=AuthMeResponse)
async def me(ctx: AuthedSession) -> AuthMeResponse:
    session, current = ctx
    accounts_count = await session.scalar(
        select(func.count(Account.id)).where(Account.is_archived.is_(False))
    ) or 0
    return AuthMeResponse(
        user=UserRead.model_validate(current.user),
        is_new=current.is_new,
        accounts_count=int(accounts_count),
        onboarded=bool((current.user.settings or {}).get("onboarded", False)),
    )


@router.patch("/me", response_model=AuthMeResponse)
async def update_me(payload: UserSettingsUpdate, ctx: AuthedSession) -> AuthMeResponse:
    session, current = ctx
    settings = dict(current.user.settings or {})
    data = payload.model_dump(exclude_unset=True)
    if "onboarded" in data:
        settings["onboarded"] = bool(data["onboarded"])
    current.user.settings = settings
    flag_modified(current.user, "settings")
    await session.flush()
    accounts_count = await session.scalar(
        select(func.count(Account.id)).where(Account.is_archived.is_(False))
    ) or 0
    return AuthMeResponse(
        user=UserRead.model_validate(current.user),
        is_new=False,
        accounts_count=int(accounts_count),
        onboarded=bool(settings.get("onboarded", False)),
    )
