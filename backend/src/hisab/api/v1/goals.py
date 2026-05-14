from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, status
from sqlalchemy import select

from hisab.deps import AuthedSession
from hisab.errors import ApiError
from hisab.models import Account, Goal
from hisab.schemas import (
    GoalCreate,
    GoalProgressRead,
    GoalRead,
    GoalUpdate,
    TopupBody,
    WithdrawBody,
)
from hisab.services import goals as goals_svc
from hisab.services import ledger

router = APIRouter(prefix="/goals", tags=["goals"])


async def _read(session, goal: Goal) -> GoalRead:
    env = await session.scalar(select(Account).where(Account.id == goal.envelope_account_id))
    if env is None:
        raise ApiError(500, "INTERNAL", "envelope missing")
    # The `recalc_account_balance` trigger updates current_balance in the DB
    # outside SQLAlchemy's awareness, so the identity-mapped instance can be
    # stale right after a ledger op. Refresh before serializing.
    await session.refresh(env, attribute_names=["current_balance"])
    return GoalRead(
        id=goal.id,
        envelope_account_id=goal.envelope_account_id,
        name=goal.name,
        target_amount=goal.target_amount,
        target_date=goal.target_date,
        status=goal.status,
        icon=goal.icon,
        color=goal.color,
        current_balance=env.current_balance,
        created_at=goal.created_at,
    )


@router.get("", response_model=list[GoalRead])
async def list_goals(ctx: AuthedSession):
    session, current = ctx
    rows = await goals_svc.list_goals(session, user_id=current.user.id)
    return [await _read(session, g) for g in rows]


@router.post("", response_model=GoalRead, status_code=status.HTTP_201_CREATED)
async def create_goal(payload: GoalCreate, ctx: AuthedSession):
    session, current = ctx
    g = await goals_svc.create_goal(
        session,
        user_id=current.user.id,
        name=payload.name,
        target_amount=payload.target_amount,
        target_date=payload.target_date,
        icon=payload.icon,
        color=payload.color,
    )
    return await _read(session, g)


@router.get("/{goal_id}", response_model=GoalRead)
async def get_goal(goal_id: uuid.UUID, ctx: AuthedSession):
    session, current = ctx
    g, _env = await goals_svc.get_goal_with_envelope(
        session, user_id=current.user.id, goal_id=goal_id
    )
    return await _read(session, g)


@router.patch("/{goal_id}", response_model=GoalRead)
async def update_goal(goal_id: uuid.UUID, payload: GoalUpdate, ctx: AuthedSession):
    session, current = ctx
    data = payload.model_dump(exclude_unset=True)
    g = await goals_svc.update_goal(
        session, user_id=current.user.id, goal_id=goal_id, **data
    )
    return await _read(session, g)


@router.delete("/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_goal(goal_id: uuid.UUID, ctx: AuthedSession):
    session, current = ctx
    await goals_svc.delete_goal(session, user_id=current.user.id, goal_id=goal_id)
    return None


@router.get("/{goal_id}/progress", response_model=GoalProgressRead)
async def get_progress(goal_id: uuid.UUID, ctx: AuthedSession):
    session, current = ctx
    p = await goals_svc.goal_progress(session, user_id=current.user.id, goal_id=goal_id)
    return GoalProgressRead(
        current=p.current,
        target=p.target,
        percent=p.percent,
        eta_months=p.eta_months,
        avg_monthly=p.avg_monthly,
    )


@router.post("/{goal_id}/topup", response_model=GoalRead)
async def topup(goal_id: uuid.UUID, payload: TopupBody, ctx: AuthedSession):
    session, current = ctx
    g, env = await goals_svc.get_goal_with_envelope(
        session, user_id=current.user.id, goal_id=goal_id
    )
    await ledger.goal_topup(
        session,
        user_id=current.user.id,
        amount=payload.amount,
        from_account_id=payload.from_account_id,
        envelope_account_id=env.id,
        occurred_at=datetime.now(UTC),
        description=payload.description,
    )
    await goals_svc.maybe_mark_completed(session, g.id)
    g = await session.scalar(select(Goal).where(Goal.id == g.id))
    return await _read(session, g)  # type: ignore[arg-type]


@router.post("/{goal_id}/withdraw", response_model=GoalRead)
async def withdraw(goal_id: uuid.UUID, payload: WithdrawBody, ctx: AuthedSession):
    session, current = ctx
    g, env = await goals_svc.get_goal_with_envelope(
        session, user_id=current.user.id, goal_id=goal_id
    )
    # A withdrawal is just a transfer envelope → asset.
    await ledger.create_transfer(
        session,
        user_id=current.user.id,
        amount=payload.amount,
        from_account_id=env.id,
        to_account_id=payload.to_account_id,
        occurred_at=datetime.now(UTC),
        description=payload.description or f"Возврат из «{g.name}»",
    )
    return await _read(session, g)
