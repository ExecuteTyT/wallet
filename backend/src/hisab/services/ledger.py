"""Ledger service: every monetary mutation funnels through here.

Sprint 1 ships a working `create_expense` (used by tests and the import
service). Other operations are stubbed and complete in Sprint 2.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hisab.errors import ApiError
from hisab.models import Account, Category, Posting, Transaction
from hisab.models.enums import (
    AccountSubtype,
    AccountType,
    PostingSide,
    TxSource,
    TxType,
)


async def _get_owned(session: AsyncSession, model, obj_id: uuid.UUID):
    res = await session.scalar(select(model).where(model.id == obj_id))
    if res is None:
        raise ApiError(404, "NOT_FOUND", f"{model.__name__} not found")
    return res


async def get_or_create_category_account(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    category: Category,
) -> Account:
    """Lazily materialize a 1:1 account for a category.

    Categories drive UX picking; their *accounts* are what ledger postings
    point at. Created on first use to avoid a forest of unused rows.
    """
    existing = await session.scalar(
        select(Account).where(Account.category_id == category.id, Account.user_id == user_id)
    )
    if existing is not None:
        return existing

    acc = Account(
        user_id=user_id,
        name=category.name,
        type=AccountType(category.kind).value,
        subtype=AccountSubtype.category.value,
        category_id=category.id,
    )
    session.add(acc)
    await session.flush()
    return acc


async def create_expense(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    amount: Decimal,
    account_id: uuid.UUID,
    category_id: uuid.UUID,
    occurred_at: datetime,
    description: str | None = None,
    source: TxSource = TxSource.manual,
    external_id: str | None = None,
) -> Transaction:
    if amount <= 0:
        raise ApiError(422, "VALIDATION_ERROR", "amount must be > 0")

    asset_acc = await _get_owned(session, Account, account_id)
    if asset_acc.type != AccountType.asset.value:
        raise ApiError(422, "VALIDATION_ERROR", "source account must be of type 'asset'")

    category = await _get_owned(session, Category, category_id)
    if category.kind != AccountType.expense.value:
        raise ApiError(422, "VALIDATION_ERROR", "category must be of kind 'expense'")

    expense_acc = await get_or_create_category_account(
        session, user_id=user_id, category=category
    )

    tx = Transaction(
        user_id=user_id,
        type=TxType.expense.value,
        source=source.value,
        amount=amount,
        occurred_at=occurred_at,
        description=description,
        external_id=external_id,
    )
    session.add(tx)
    await session.flush()

    session.add(
        Posting(
            transaction_id=tx.id,
            account_id=expense_acc.id,
            side=PostingSide.debit.value,
            amount=amount,
        )
    )
    session.add(
        Posting(
            transaction_id=tx.id,
            account_id=asset_acc.id,
            side=PostingSide.credit.value,
            amount=amount,
        )
    )
    await session.flush()
    return tx


# --- Stubs for Sprint 2 ---------------------------------------------------


async def create_income(*args, **kwargs):
    raise NotImplementedError("create_income lands in Sprint 2 (S2-T1)")


async def create_transfer(*args, **kwargs):
    raise NotImplementedError("create_transfer lands in Sprint 2 (S2-T1)")


async def goal_topup(*args, **kwargs):
    raise NotImplementedError("goal_topup lands in Sprint 4 (S4-T4)")


async def debt_payment(*args, **kwargs):
    raise NotImplementedError("debt_payment lands in Sprint 2 (S2-T1)")
