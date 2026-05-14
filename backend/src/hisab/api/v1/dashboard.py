from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import select

from hisab.api.v1.transactions import _hydrate
from hisab.deps import AuthedSession
from hisab.models import Account, Transaction
from hisab.schemas import (
    AccountRead,
    DashboardRead,
    IncomeExpenseRead,
)
from hisab.services import analytics

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardRead)
async def get_dashboard(ctx: AuthedSession):
    session, current = ctx
    snap = await analytics.dashboard(session, current.user.id)
    accounts = (
        await session.scalars(
            select(Account)
            .where(Account.is_archived.is_(False))
            .order_by(Account.sort_order, Account.created_at)
        )
    ).all()
    recent_rows = (
        await session.scalars(
            select(Transaction)
            .order_by(Transaction.occurred_at.desc(), Transaction.id.desc())
            .limit(5)
        )
    ).all()
    recent = [await _hydrate(session, t) for t in recent_rows]
    return DashboardRead(
        free_money=snap.free_money,
        month=IncomeExpenseRead(
            income=snap.month.income,
            expense=snap.month.expense,
            save_rate=snap.month.save_rate,
        ),
        accounts=[AccountRead.model_validate(a) for a in accounts],
        recent_transactions=recent,
    )
