"""Account reconciliation: snap the ledger to a reported actual balance.

Writes a `reconciliations` row regardless of delta. When delta != 0 we also
create an adjustment transaction so the ledger stays self-consistent.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hisab.errors import ApiError
from hisab.models import Account, Category, Reconciliation
from hisab.models.enums import AccountType, TxSource
from hisab.services import ledger


@dataclass(frozen=True, slots=True)
class ReconciliationResult:
    expected: Decimal
    actual: Decimal
    delta: Decimal
    adjustment_tx_id: uuid.UUID | None
    reconciliation_id: uuid.UUID


async def reconcile_account(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    account_id: uuid.UUID,
    actual: Decimal,
    delta_category_id: uuid.UUID | None = None,
    note: str | None = None,
) -> ReconciliationResult:
    acc = await session.scalar(select(Account).where(Account.id == account_id))
    if acc is None:
        raise ApiError(404, "NOT_FOUND", "account not found")
    if acc.type != AccountType.asset.value:
        raise ApiError(422, "VALIDATION_ERROR", "only asset accounts can be reconciled")

    # The trigger may have updated the balance outside SQLAlchemy's awareness.
    await session.refresh(acc, attribute_names=["current_balance"])
    expected = Decimal(acc.current_balance)
    actual_q = Decimal(actual).quantize(Decimal("0.01"))
    delta = (actual_q - expected).quantize(Decimal("0.01"))

    adj_tx_id: uuid.UUID | None = None
    if delta != 0:
        if delta_category_id is None:
            raise ApiError(
                422,
                "VALIDATION_ERROR",
                "delta != 0 but no category provided to absorb it",
            )
        category = await session.scalar(
            select(Category).where(Category.id == delta_category_id)
        )
        if category is None:
            raise ApiError(404, "NOT_FOUND", "delta category not found")

        when = datetime.now(UTC)
        amount = abs(delta)
        if delta > 0:
            if category.kind != "income":
                raise ApiError(422, "VALIDATION_ERROR", "delta > 0 requires income category")
            tx = await ledger.create_income(
                session,
                user_id=user_id,
                amount=amount,
                account_id=account_id,
                category_id=delta_category_id,
                occurred_at=when,
                description=note or "Сверка: излишек",
                source=TxSource.reconciliation,
            )
        else:
            if category.kind != "expense":
                raise ApiError(422, "VALIDATION_ERROR", "delta < 0 requires expense category")
            tx = await ledger.create_expense(
                session,
                user_id=user_id,
                amount=amount,
                account_id=account_id,
                category_id=delta_category_id,
                occurred_at=when,
                description=note or "Сверка: недостача",
                source=TxSource.reconciliation,
            )
        adj_tx_id = tx.id

    recon = Reconciliation(
        user_id=user_id,
        account_id=account_id,
        expected=expected,
        actual=actual_q,
        adjustment_tx_id=adj_tx_id,
        note=note,
    )
    session.add(recon)
    await session.flush()
    return ReconciliationResult(
        expected=expected,
        actual=actual_q,
        delta=delta,
        adjustment_tx_id=adj_tx_id,
        reconciliation_id=recon.id,
    )
