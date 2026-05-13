from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import func, select

from hisab.deps import AuthedSession
from hisab.models import Account
from hisab.schemas import AuthMeResponse, UserRead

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
    )
