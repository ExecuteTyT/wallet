from __future__ import annotations

import uuid

from fastapi import APIRouter, status
from sqlalchemy import select

from hisab.deps import AuthedSession
from hisab.errors import ApiError
from hisab.models import Account
from hisab.schemas import (
    AccountCreate,
    AccountRead,
    AccountUpdate,
    BalanceRead,
    ReconcileBody,
    ReconcileResponse,
)
from hisab.services import reconcile as reconcile_svc

router = APIRouter(prefix="/accounts", tags=["accounts"])


async def _get_account(session, user_id, account_id: uuid.UUID) -> Account:
    acc = await session.scalar(select(Account).where(Account.id == account_id))
    if acc is None:
        raise ApiError(404, "NOT_FOUND", "account not found")
    return acc


@router.get("", response_model=list[AccountRead])
async def list_accounts(ctx: AuthedSession, include_archived: bool = False):
    session, _ = ctx
    stmt = select(Account).order_by(Account.sort_order, Account.created_at)
    if not include_archived:
        stmt = stmt.where(Account.is_archived.is_(False))
    rows = (await session.scalars(stmt)).all()
    return [AccountRead.model_validate(r) for r in rows]


@router.post("", response_model=AccountRead, status_code=status.HTTP_201_CREATED)
async def create_account(payload: AccountCreate, ctx: AuthedSession):
    session, current = ctx
    acc = Account(
        user_id=current.user.id,
        name=payload.name,
        type=payload.type,
        subtype=payload.subtype,
        currency=payload.currency,
        opening_balance=payload.opening_balance,
        current_balance=payload.opening_balance,
        counterparty=payload.counterparty,
        sort_order=payload.sort_order,
    )
    session.add(acc)
    await session.flush()
    await session.refresh(acc)
    return AccountRead.model_validate(acc)


@router.get("/{account_id}", response_model=AccountRead)
async def get_account(account_id: uuid.UUID, ctx: AuthedSession):
    session, current = ctx
    acc = await _get_account(session, current.user.id, account_id)
    return AccountRead.model_validate(acc)


@router.patch("/{account_id}", response_model=AccountRead)
async def update_account(account_id: uuid.UUID, payload: AccountUpdate, ctx: AuthedSession):
    session, current = ctx
    acc = await _get_account(session, current.user.id, account_id)
    data = payload.model_dump(exclude_unset=True)
    if "opening_balance" in data:
        # Adjust current_balance by the same delta so the trigger-computed value
        # stays consistent without recreating postings.
        delta = data["opening_balance"] - acc.opening_balance
        acc.opening_balance = data["opening_balance"]
        acc.current_balance = acc.current_balance + delta
        data.pop("opening_balance")
    for k, v in data.items():
        setattr(acc, k, v)
    await session.flush()
    await session.refresh(acc)
    return AccountRead.model_validate(acc)


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_account(account_id: uuid.UUID, ctx: AuthedSession):
    session, current = ctx
    acc = await _get_account(session, current.user.id, account_id)
    acc.is_archived = True
    await session.flush()
    return None


@router.get("/{account_id}/balance", response_model=BalanceRead)
async def get_balance(account_id: uuid.UUID, ctx: AuthedSession):
    session, current = ctx
    acc = await _get_account(session, current.user.id, account_id)
    return BalanceRead(
        opening=acc.opening_balance,
        current=acc.current_balance,
        expected=acc.current_balance,
    )


@router.post("/{account_id}/reconcile", response_model=ReconcileResponse)
async def reconcile(
    account_id: uuid.UUID, payload: ReconcileBody, ctx: AuthedSession
):
    session, current = ctx
    result = await reconcile_svc.reconcile_account(
        session,
        user_id=current.user.id,
        account_id=account_id,
        actual=payload.actual,
        delta_category_id=payload.delta_category_id,
        note=payload.note,
    )
    return ReconcileResponse(
        expected=result.expected,
        actual=result.actual,
        delta=result.delta,
        adjustment_tx_id=result.adjustment_tx_id,
        reconciliation_id=result.reconciliation_id,
    )
