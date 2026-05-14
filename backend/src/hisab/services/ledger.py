"""Ledger service: every monetary mutation funnels through here.

Double-entry invariants:
- Every transaction writes ≥2 postings; ∑debits = ∑credits (DB trigger enforces).
- Sign conventions per account type are encoded in `recalc_account_balance`:
  - DEBIT increases asset/expense/envelope, decreases liability/equity/income.
  - CREDIT inverts.

API endpoints MUST NOT write to `postings` directly. They call functions here.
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


def _require_positive(amount: Decimal) -> None:
    if amount is None or amount <= 0:
        raise ApiError(422, "VALIDATION_ERROR", "amount must be > 0")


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


async def _post_two(
    session: AsyncSession,
    tx: Transaction,
    *,
    debit_account_id: uuid.UUID,
    credit_account_id: uuid.UUID,
    amount: Decimal,
) -> None:
    session.add(
        Posting(
            transaction_id=tx.id,
            account_id=debit_account_id,
            side=PostingSide.debit.value,
            amount=amount,
        )
    )
    session.add(
        Posting(
            transaction_id=tx.id,
            account_id=credit_account_id,
            side=PostingSide.credit.value,
            amount=amount,
        )
    )
    await session.flush()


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
    counterparty: str | None = None,
) -> Transaction:
    _require_positive(amount)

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
        counterparty=counterparty,
    )
    session.add(tx)
    await session.flush()
    await _post_two(
        session,
        tx,
        debit_account_id=expense_acc.id,
        credit_account_id=asset_acc.id,
        amount=amount,
    )
    return tx


async def create_income(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    amount: Decimal,
    account_id: uuid.UUID,
    category_id: uuid.UUID,
    occurred_at: datetime,
    project_id: uuid.UUID | None = None,
    description: str | None = None,
    source: TxSource = TxSource.manual,
    external_id: str | None = None,
    counterparty: str | None = None,
) -> Transaction:
    """DEBIT asset (money arrives) → CREDIT income (revenue recognized)."""
    _require_positive(amount)

    asset_acc = await _get_owned(session, Account, account_id)
    if asset_acc.type != AccountType.asset.value:
        raise ApiError(422, "VALIDATION_ERROR", "destination account must be of type 'asset'")

    category = await _get_owned(session, Category, category_id)
    if category.kind != AccountType.income.value:
        raise ApiError(422, "VALIDATION_ERROR", "category must be of kind 'income'")

    income_acc = await get_or_create_category_account(
        session, user_id=user_id, category=category
    )

    tx = Transaction(
        user_id=user_id,
        type=TxType.income.value,
        source=source.value,
        amount=amount,
        occurred_at=occurred_at,
        description=description,
        project_id=project_id,
        external_id=external_id,
        counterparty=counterparty,
    )
    session.add(tx)
    await session.flush()
    await _post_two(
        session,
        tx,
        debit_account_id=asset_acc.id,
        credit_account_id=income_acc.id,
        amount=amount,
    )
    return tx


async def create_transfer(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    amount: Decimal,
    from_account_id: uuid.UUID,
    to_account_id: uuid.UUID,
    occurred_at: datetime,
    description: str | None = None,
    source: TxSource = TxSource.manual,
    external_id: str | None = None,
) -> Transaction:
    """DEBIT destination → CREDIT source. Same account is rejected."""
    _require_positive(amount)
    if from_account_id == to_account_id:
        raise ApiError(422, "VALIDATION_ERROR", "from and to accounts must differ")

    src = await _get_owned(session, Account, from_account_id)
    dst = await _get_owned(session, Account, to_account_id)

    # Transfers move value between asset-like accounts. Liability/income/expense
    # transfers exist in theory but are out of MVP scope.
    allowed = {AccountType.asset.value, AccountType.envelope.value}
    if src.type not in allowed or dst.type not in allowed:
        raise ApiError(
            422,
            "VALIDATION_ERROR",
            "transfers are only supported between asset/envelope accounts",
        )

    tx = Transaction(
        user_id=user_id,
        type=TxType.transfer.value,
        source=source.value,
        amount=amount,
        occurred_at=occurred_at,
        description=description,
        external_id=external_id,
    )
    session.add(tx)
    await session.flush()
    await _post_two(
        session,
        tx,
        debit_account_id=dst.id,
        credit_account_id=src.id,
        amount=amount,
    )
    return tx


async def goal_topup(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    amount: Decimal,
    from_account_id: uuid.UUID,
    envelope_account_id: uuid.UUID,
    occurred_at: datetime,
    description: str | None = None,
) -> Transaction:
    """Move money from an asset account into a goal envelope.

    Mechanically identical to a transfer but tx.type='goal_topup' for analytics.
    """
    _require_positive(amount)
    if from_account_id == envelope_account_id:
        raise ApiError(422, "VALIDATION_ERROR", "from and envelope must differ")

    src = await _get_owned(session, Account, from_account_id)
    env = await _get_owned(session, Account, envelope_account_id)
    if src.type != AccountType.asset.value:
        raise ApiError(422, "VALIDATION_ERROR", "source must be 'asset'")
    if env.type != AccountType.envelope.value:
        raise ApiError(422, "VALIDATION_ERROR", "destination must be 'envelope'")

    tx = Transaction(
        user_id=user_id,
        type=TxType.goal_topup.value,
        source=TxSource.manual.value,
        amount=amount,
        occurred_at=occurred_at,
        description=description,
    )
    session.add(tx)
    await session.flush()
    await _post_two(
        session,
        tx,
        debit_account_id=env.id,
        credit_account_id=src.id,
        amount=amount,
    )
    return tx


async def debt_payment(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    amount: Decimal,
    liability_account_id: uuid.UUID,
    from_account_id: uuid.UUID,
    occurred_at: datetime,
    description: str | None = None,
) -> Transaction:
    """DEBIT liability (reduces it) → CREDIT asset (money leaves)."""
    _require_positive(amount)
    liab = await _get_owned(session, Account, liability_account_id)
    asset = await _get_owned(session, Account, from_account_id)
    if liab.type != AccountType.liability.value:
        raise ApiError(422, "VALIDATION_ERROR", "target must be 'liability'")
    if asset.type != AccountType.asset.value:
        raise ApiError(422, "VALIDATION_ERROR", "source must be 'asset'")

    tx = Transaction(
        user_id=user_id,
        type=TxType.debt_payment.value,
        source=TxSource.manual.value,
        amount=amount,
        occurred_at=occurred_at,
        description=description,
    )
    session.add(tx)
    await session.flush()
    await _post_two(
        session,
        tx,
        debit_account_id=liab.id,
        credit_account_id=asset.id,
        amount=amount,
    )
    return tx


async def delete_transaction(
    session: AsyncSession, *, user_id: uuid.UUID, tx_id: uuid.UUID
) -> None:
    """Hard-delete a transaction; postings cascade. Balances recalc via trigger."""
    tx = await session.scalar(select(Transaction).where(Transaction.id == tx_id))
    if tx is None:
        raise ApiError(404, "NOT_FOUND", "transaction not found")
    if tx.user_id != user_id:
        raise ApiError(404, "NOT_FOUND", "transaction not found")
    await session.delete(tx)
    await session.flush()
