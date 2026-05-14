"""Aggregate analytics: every read of money totals goes through here.

All functions accept (user_id, period) and return Decimal or list of dataclass
records. The caller is responsible for setting `app.user_id` on the session
before calling; RLS does the rest.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from sqlalchemy import and_, func, literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from hisab.models import Account, Posting, Project, Transaction
from hisab.models.enums import AccountType, PostingSide, TxType
from hisab.services.periods import Period, current_month, last_n_months

# ---------- shared helpers ----------


def _amount_signed(side: str, account_type: str) -> Decimal:
    """How much a single posting changes an account's balance.

    Matches `recalc_account_balance()` in migration 0002.
    """
    asset_like = {AccountType.asset.value, AccountType.expense.value, AccountType.envelope.value}
    if side == PostingSide.debit.value:
        return Decimal(1) if account_type in asset_like else Decimal(-1)
    return Decimal(-1) if account_type in asset_like else Decimal(1)


# ---------- free money ----------


async def free_money(session: AsyncSession, user_id: uuid.UUID) -> Decimal:
    """Sum(asset.current_balance) - Sum(envelope.current_balance)."""
    assets = await session.scalar(
        select(func.coalesce(func.sum(Account.current_balance), 0)).where(
            Account.user_id == user_id,
            Account.type == AccountType.asset.value,
            Account.is_archived.is_(False),
        )
    ) or Decimal(0)
    envelopes = await session.scalar(
        select(func.coalesce(func.sum(Account.current_balance), 0)).where(
            Account.user_id == user_id,
            Account.type == AccountType.envelope.value,
            Account.is_archived.is_(False),
        )
    ) or Decimal(0)
    return Decimal(assets) - Decimal(envelopes)


# ---------- save rate ----------


async def _period_income(session: AsyncSession, user_id: uuid.UUID, period: Period) -> Decimal:
    """Sum of CREDIT postings against income accounts in the period."""
    stmt = (
        select(func.coalesce(func.sum(Posting.amount), 0))
        .join(Transaction, Transaction.id == Posting.transaction_id)
        .join(Account, Account.id == Posting.account_id)
        .where(
            Transaction.user_id == user_id,
            Transaction.occurred_at >= period.start,
            Transaction.occurred_at < period.end,
            Account.type == AccountType.income.value,
            Posting.side == PostingSide.credit.value,
        )
    )
    return Decimal(await session.scalar(stmt) or 0)


async def _period_expense(session: AsyncSession, user_id: uuid.UUID, period: Period) -> Decimal:
    """Sum of DEBIT postings against expense accounts in the period."""
    stmt = (
        select(func.coalesce(func.sum(Posting.amount), 0))
        .join(Transaction, Transaction.id == Posting.transaction_id)
        .join(Account, Account.id == Posting.account_id)
        .where(
            Transaction.user_id == user_id,
            Transaction.occurred_at >= period.start,
            Transaction.occurred_at < period.end,
            Account.type == AccountType.expense.value,
            Posting.side == PostingSide.debit.value,
        )
    )
    return Decimal(await session.scalar(stmt) or 0)


@dataclass(frozen=True, slots=True)
class IncomeExpense:
    income: Decimal
    expense: Decimal
    save_rate: Decimal  # 0..1, 0 if income==0


async def income_expense(
    session: AsyncSession, user_id: uuid.UUID, period: Period
) -> IncomeExpense:
    inc = await _period_income(session, user_id, period)
    exp = await _period_expense(session, user_id, period)
    rate = ((inc - exp) / inc) if inc > 0 else Decimal(0)
    return IncomeExpense(income=inc, expense=exp, save_rate=rate.quantize(Decimal("0.0001")))


# ---------- breakdowns ----------


@dataclass(frozen=True, slots=True)
class CategoryBucket:
    category_id: uuid.UUID | None
    name: str
    color: str | None
    total: Decimal


async def expense_by_category(
    session: AsyncSession, user_id: uuid.UUID, period: Period
) -> list[CategoryBucket]:
    stmt = (
        select(
            Account.category_id,
            Account.name,
            func.coalesce(func.sum(Posting.amount), 0).label("total"),
        )
        .join(Transaction, Transaction.id == Posting.transaction_id)
        .join(Account, Account.id == Posting.account_id)
        .where(
            Transaction.user_id == user_id,
            Transaction.occurred_at >= period.start,
            Transaction.occurred_at < period.end,
            Account.type == AccountType.expense.value,
            Posting.side == PostingSide.debit.value,
        )
        .group_by(Account.category_id, Account.name)
        .order_by(func.sum(Posting.amount).desc())
    )
    rows = (await session.execute(stmt)).all()
    return [
        CategoryBucket(
            category_id=r.category_id,
            name=r.name,
            color=None,
            total=Decimal(r.total or 0),
        )
        for r in rows
    ]


async def income_by_source(
    session: AsyncSession, user_id: uuid.UUID, period: Period
) -> list[CategoryBucket]:
    """Group income by source category."""
    stmt = (
        select(
            Account.category_id,
            Account.name,
            func.coalesce(func.sum(Posting.amount), 0).label("total"),
        )
        .join(Transaction, Transaction.id == Posting.transaction_id)
        .join(Account, Account.id == Posting.account_id)
        .where(
            Transaction.user_id == user_id,
            Transaction.occurred_at >= period.start,
            Transaction.occurred_at < period.end,
            Account.type == AccountType.income.value,
            Posting.side == PostingSide.credit.value,
        )
        .group_by(Account.category_id, Account.name)
        .order_by(func.sum(Posting.amount).desc())
    )
    rows = (await session.execute(stmt)).all()
    return [
        CategoryBucket(
            category_id=r.category_id,
            name=r.name,
            color=None,
            total=Decimal(r.total or 0),
        )
        for r in rows
    ]


@dataclass(frozen=True, slots=True)
class ProjectBucket:
    project_id: uuid.UUID | None
    code: str | None
    name: str
    color: str | None
    total: Decimal


async def income_by_project(
    session: AsyncSession, user_id: uuid.UUID, period: Period
) -> list[ProjectBucket]:
    no_project = literal("Без проекта")
    stmt = (
        select(
            Transaction.project_id,
            Project.code,
            func.coalesce(Project.name, no_project).label("name"),
            Project.color,
            func.coalesce(func.sum(Transaction.amount), 0).label("total"),
        )
        .select_from(Transaction)
        .outerjoin(Project, Project.id == Transaction.project_id)
        .where(
            Transaction.user_id == user_id,
            Transaction.occurred_at >= period.start,
            Transaction.occurred_at < period.end,
            Transaction.type == TxType.income.value,
        )
        .group_by(Transaction.project_id, Project.code, Project.name, Project.color)
        .order_by(func.sum(Transaction.amount).desc())
    )
    rows = (await session.execute(stmt)).all()
    return [
        ProjectBucket(
            project_id=r.project_id,
            code=r.code,
            name=r.name,
            color=r.color,
            total=Decimal(r.total or 0),
        )
        for r in rows
    ]


# ---------- timelines ----------


@dataclass(frozen=True, slots=True)
class TimelinePoint:
    period: str  # ISO date (YYYY-MM-DD) or YYYY-MM
    income: Decimal
    expense: Decimal


async def income_vs_expense(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    n: int = 6,
    tz: str = "Europe/Moscow",
    now: datetime | None = None,
) -> list[TimelinePoint]:
    """One bucket per month for the last `n` months."""
    periods = last_n_months(n, tz=tz, now=now)
    out: list[TimelinePoint] = []
    for p in periods:
        ie = await income_expense(session, user_id, p)
        out.append(TimelinePoint(period=p.label, income=ie.income, expense=ie.expense))
    return out


@dataclass(frozen=True, slots=True)
class BalancePoint:
    date: str  # YYYY-MM-DD
    balance: Decimal


async def balance_timeline(
    session: AsyncSession,
    user_id: uuid.UUID,
    period: Period,
    *,
    account_id: uuid.UUID | None = None,
) -> list[BalancePoint]:
    """Running balance per day within the period.

    Includes a starting point = balance just before `period.start`. One SQL
    query against postings, bucketed by day; running sum done in Python.
    """
    posting_filter = [
        Transaction.user_id == user_id,
        Transaction.occurred_at < period.end,
    ]
    if account_id is not None:
        posting_filter.append(Posting.account_id == account_id)
        acc = await session.scalar(
            select(Account).where(Account.id == account_id, Account.user_id == user_id)
        )
        opening = Decimal(acc.opening_balance) if acc else Decimal(0)
    else:
        # Aggregate over all asset accounts.
        posting_filter.append(Account.type == AccountType.asset.value)
        opening = Decimal(
            await session.scalar(
                select(func.coalesce(func.sum(Account.opening_balance), 0)).where(
                    Account.user_id == user_id,
                    Account.type == AccountType.asset.value,
                )
            )
            or 0
        )

    day = func.date(Transaction.occurred_at.op("AT TIME ZONE")(literal("UTC")))
    signed = func.sum(
        func.case(
            (
                and_(
                    Posting.side == PostingSide.debit.value,
                    Account.type.in_(
                        [
                            AccountType.asset.value,
                            AccountType.expense.value,
                            AccountType.envelope.value,
                        ]
                    ),
                ),
                Posting.amount,
            ),
            (
                and_(
                    Posting.side == PostingSide.credit.value,
                    Account.type.in_(
                        [
                            AccountType.asset.value,
                            AccountType.expense.value,
                            AccountType.envelope.value,
                        ]
                    ),
                ),
                -Posting.amount,
            ),
            else_=Decimal(0),
        )
    )
    stmt = (
        select(day.label("d"), signed.label("delta"))
        .join(Transaction, Transaction.id == Posting.transaction_id)
        .join(Account, Account.id == Posting.account_id)
        .where(*posting_filter)
        .group_by("d")
        .order_by("d")
    )
    rows = (await session.execute(stmt)).all()

    # Running sum starting at `opening` (which is the balance before any tx).
    points: list[BalancePoint] = []
    running = opening
    # Include opening as the first point at period.start - 1 day, for the chart.
    points.append(
        BalancePoint(date=period.start.date().isoformat(), balance=running)
    )
    for r in rows:
        running = running + Decimal(r.delta or 0)
        if r.d is None:
            continue
        d_iso = r.d.isoformat() if hasattr(r.d, "isoformat") else str(r.d)
        if d_iso < period.start.date().isoformat():
            # These rows contribute to the opening "running" but we don't emit
            # individual points before the requested window.
            points[0] = BalancePoint(date=points[0].date, balance=running)
            continue
        points.append(BalancePoint(date=d_iso, balance=running))
    return points


# ---------- dashboard combo ----------


@dataclass(frozen=True, slots=True)
class DashboardSnapshot:
    free_money: Decimal
    month: IncomeExpense
    accounts_count: int


async def dashboard(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    tz: str = "Europe/Moscow",
    now: datetime | None = None,
) -> DashboardSnapshot:
    fm = await free_money(session, user_id)
    month = await income_expense(session, user_id, current_month(tz=tz, now=now))
    accounts_count = (
        await session.scalar(
            select(func.count(Account.id)).where(
                Account.user_id == user_id,
                Account.is_archived.is_(False),
                Account.type == AccountType.asset.value,
            )
        )
        or 0
    )
    return DashboardSnapshot(free_money=fm, month=month, accounts_count=int(accounts_count))
