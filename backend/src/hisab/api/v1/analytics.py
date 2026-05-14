from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Query

from hisab.deps import AuthedSession
from hisab.schemas import (
    BalancePointRead,
    CategoryBucketRead,
    IncomeExpenseRead,
    ProjectBucketRead,
    TimelinePointRead,
)
from hisab.services import analytics
from hisab.services.periods import current_month, parse_range

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _period(start: datetime | None, end: datetime | None):
    return parse_range(start, end, fallback=current_month())


@router.get("/expense-by-category", response_model=list[CategoryBucketRead])
async def expense_by_category(
    ctx: AuthedSession,
    from_: datetime | None = Query(default=None, alias="from"),
    to: datetime | None = Query(default=None),
):
    session, current = ctx
    p = _period(from_, to)
    buckets = await analytics.expense_by_category(session, current.user.id, p)
    return [
        CategoryBucketRead(
            category_id=b.category_id, name=b.name, color=b.color, total=b.total
        )
        for b in buckets
    ]


@router.get("/income-by-source", response_model=list[CategoryBucketRead])
async def income_by_source(
    ctx: AuthedSession,
    from_: datetime | None = Query(default=None, alias="from"),
    to: datetime | None = Query(default=None),
):
    session, current = ctx
    p = _period(from_, to)
    buckets = await analytics.income_by_source(session, current.user.id, p)
    return [
        CategoryBucketRead(
            category_id=b.category_id, name=b.name, color=b.color, total=b.total
        )
        for b in buckets
    ]


@router.get("/income-by-project", response_model=list[ProjectBucketRead])
async def income_by_project(
    ctx: AuthedSession,
    from_: datetime | None = Query(default=None, alias="from"),
    to: datetime | None = Query(default=None),
):
    session, current = ctx
    p = _period(from_, to)
    buckets = await analytics.income_by_project(session, current.user.id, p)
    return [
        ProjectBucketRead(
            project_id=b.project_id,
            code=b.code,
            name=b.name,
            color=b.color,
            total=b.total,
        )
        for b in buckets
    ]


@router.get("/income-vs-expense", response_model=list[TimelinePointRead])
async def income_vs_expense(
    ctx: AuthedSession,
    n: int = Query(default=6, ge=1, le=24),
):
    session, current = ctx
    pts = await analytics.income_vs_expense(session, current.user.id, n=n)
    return [
        TimelinePointRead(period=p.period, income=p.income, expense=p.expense) for p in pts
    ]


@router.get("/balance-timeline", response_model=list[BalancePointRead])
async def balance_timeline(
    ctx: AuthedSession,
    from_: datetime | None = Query(default=None, alias="from"),
    to: datetime | None = Query(default=None),
    account_id: uuid.UUID | None = None,
):
    session, current = ctx
    p = _period(from_, to)
    pts = await analytics.balance_timeline(session, current.user.id, p, account_id=account_id)
    return [BalancePointRead(date=pt.date, balance=pt.balance) for pt in pts]


@router.get("/summary", response_model=IncomeExpenseRead)
async def summary(
    ctx: AuthedSession,
    from_: datetime | None = Query(default=None, alias="from"),
    to: datetime | None = Query(default=None),
):
    session, current = ctx
    p = _period(from_, to)
    ie = await analytics.income_expense(session, current.user.id, p)
    return IncomeExpenseRead(income=ie.income, expense=ie.expense, save_rate=ie.save_rate)
