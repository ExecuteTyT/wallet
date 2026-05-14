"""Goals: an envelope account + a target."""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from hisab.errors import ApiError
from hisab.models import Account, Goal, Posting, Transaction
from hisab.models.enums import AccountSubtype, AccountType, PostingSide, TxType


async def _get_owned_goal(session: AsyncSession, goal_id: uuid.UUID) -> Goal:
    g = await session.scalar(select(Goal).where(Goal.id == goal_id))
    if g is None:
        raise ApiError(404, "NOT_FOUND", "goal not found")
    return g


async def create_goal(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    name: str,
    target_amount: Decimal,
    target_date: date | None = None,
    icon: str | None = None,
    color: str | None = None,
) -> Goal:
    """Create a goal + its envelope account atomically.

    Order: insert envelope account (without goal_id), insert goal pointing at
    the envelope, then back-fill envelope.goal_id. All inside one session
    transaction so a failure leaves no orphans.
    """
    if target_amount <= 0:
        raise ApiError(422, "VALIDATION_ERROR", "target_amount must be > 0")
    if not name.strip():
        raise ApiError(422, "VALIDATION_ERROR", "name is required")

    envelope = Account(
        user_id=user_id,
        name=name.strip(),
        type=AccountType.envelope.value,
        subtype=AccountSubtype.goal.value,
    )
    session.add(envelope)
    await session.flush()

    goal = Goal(
        user_id=user_id,
        envelope_account_id=envelope.id,
        name=name.strip(),
        target_amount=target_amount,
        target_date=target_date,
        icon=icon,
        color=color or "#10b981",
    )
    session.add(goal)
    await session.flush()

    envelope.goal_id = goal.id
    await session.flush()
    return goal


async def update_goal(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    goal_id: uuid.UUID,
    name: str | None = None,
    target_amount: Decimal | None = None,
    target_date: date | None = None,
    status: str | None = None,
    icon: str | None = None,
    color: str | None = None,
) -> Goal:
    g = await _get_owned_goal(session, goal_id)
    if name is not None:
        if not name.strip():
            raise ApiError(422, "VALIDATION_ERROR", "name cannot be empty")
        g.name = name.strip()
        # Keep envelope account name in sync for the feed/list UI.
        env = await session.scalar(select(Account).where(Account.id == g.envelope_account_id))
        if env is not None:
            env.name = name.strip()
    if target_amount is not None:
        if target_amount <= 0:
            raise ApiError(422, "VALIDATION_ERROR", "target_amount must be > 0")
        g.target_amount = target_amount
    if target_date is not None:
        g.target_date = target_date
    if status is not None:
        if status not in ("active", "completed", "cancelled"):
            raise ApiError(422, "VALIDATION_ERROR", "invalid status")
        g.status = status
    if icon is not None:
        g.icon = icon
    if color is not None:
        g.color = color
    await session.flush()
    _ = user_id  # placeholder for future audit logging
    return g


async def delete_goal(
    session: AsyncSession, *, user_id: uuid.UUID, goal_id: uuid.UUID
) -> None:
    g = await _get_owned_goal(session, goal_id)
    if g.user_id != user_id:
        raise ApiError(404, "NOT_FOUND", "goal not found")
    # Block delete while envelope still has money — caller must withdraw first.
    env = await session.scalar(select(Account).where(Account.id == g.envelope_account_id))
    if env is not None and env.current_balance != 0:
        raise ApiError(
            409,
            "CONFLICT",
            "envelope still has funds; withdraw to an asset account first",
        )
    # Soft-archive envelope (FK RESTRICT on postings prevents hard delete).
    if env is not None:
        env.is_archived = True
    await session.delete(g)
    await session.flush()


@dataclass(frozen=True, slots=True)
class GoalProgress:
    current: Decimal
    target: Decimal
    percent: Decimal  # 0..1
    eta_months: int | None
    avg_monthly: Decimal


async def goal_progress(
    session: AsyncSession, *, user_id: uuid.UUID, goal_id: uuid.UUID
) -> GoalProgress:
    g = await _get_owned_goal(session, goal_id)
    env = await session.scalar(select(Account).where(Account.id == g.envelope_account_id))
    if env is None:
        raise ApiError(500, "INTERNAL", "envelope missing")
    current = Decimal(env.current_balance)
    target = Decimal(g.target_amount)
    pct = (current / target).quantize(Decimal("0.0001")) if target > 0 else Decimal(0)

    # Average monthly inflow over the last 90 days.
    cutoff = datetime.now(UTC).replace(microsecond=0)
    avg = await _avg_monthly_topup(session, env.id, since_days=90, now=cutoff)
    eta = (
        math.ceil(float((target - current) / avg))
        if avg > 0 and current < target
        else None
    )

    _ = user_id
    return GoalProgress(current=current, target=target, percent=pct, eta_months=eta, avg_monthly=avg)


async def _avg_monthly_topup(
    session: AsyncSession,
    envelope_account_id: uuid.UUID,
    *,
    since_days: int,
    now: datetime,
) -> Decimal:
    """Average DEBIT amount on the envelope per 30-day window over `since_days`."""
    from datetime import timedelta

    since = now - timedelta(days=since_days)
    stmt = (
        select(func.coalesce(func.sum(Posting.amount), 0))
        .join(Transaction, Transaction.id == Posting.transaction_id)
        .where(
            Posting.account_id == envelope_account_id,
            Posting.side == PostingSide.debit.value,
            Transaction.occurred_at >= since,
            Transaction.occurred_at <= now,
        )
    )
    total = Decimal(await session.scalar(stmt) or 0)
    return (total / Decimal(since_days / 30)) if total > 0 else Decimal(0)


async def list_goals(session: AsyncSession, *, user_id: uuid.UUID) -> list[Goal]:
    stmt = select(Goal).order_by(Goal.created_at)
    rows = (await session.scalars(stmt)).all()
    _ = user_id  # RLS filters
    return list(rows)


async def get_goal_with_envelope(
    session: AsyncSession, *, user_id: uuid.UUID, goal_id: uuid.UUID
) -> tuple[Goal, Account]:
    g = await _get_owned_goal(session, goal_id)
    env = await session.scalar(select(Account).where(Account.id == g.envelope_account_id))
    if env is None:
        raise ApiError(500, "INTERNAL", "envelope missing")
    _ = user_id
    return g, env


# Notify if a goal was just completed by the latest topup; called by the
# endpoint after a successful `ledger.goal_topup`.
async def maybe_mark_completed(
    session: AsyncSession, goal_id: uuid.UUID
) -> None:
    g = await session.scalar(select(Goal).where(Goal.id == goal_id))
    if g is None or g.status != "active":
        return
    env = await session.scalar(select(Account).where(Account.id == g.envelope_account_id))
    if env is None:
        return
    # The recalc_account_balance trigger updates current_balance directly in
    # SQL, bypassing the SQLAlchemy session cache. Refresh before reading.
    await session.refresh(env, attribute_names=["current_balance"])
    if Decimal(env.current_balance) >= Decimal(g.target_amount):
        g.status = "completed"
        await session.flush()


# Convenience alias for the import side.
TxType  # noqa: B018 (retain import for downstream use)
