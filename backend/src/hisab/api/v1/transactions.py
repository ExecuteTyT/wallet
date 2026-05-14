from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Query, status
from pydantic import BaseModel
from sqlalchemy import and_, or_, select

from hisab.api.v1.pagination import Page, decode_cursor, encode_cursor
from hisab.deps import AuthedSession
from hisab.errors import ApiError
from hisab.models import Account, Posting, Transaction
from hisab.schemas import (
    PostingRead,
    TransactionCreate,
    TransactionRead,
    TransactionUpdate,
    TransferCreate,
)
from hisab.services import ledger

router = APIRouter(prefix="/transactions", tags=["transactions"])


# ---------- Serialization helpers ----------


async def _hydrate(session, tx: Transaction) -> TransactionRead:
    postings = (
        await session.scalars(select(Posting).where(Posting.transaction_id == tx.id))
    ).all()
    # Fetch account names for the postings.
    acc_ids = list({p.account_id for p in postings})
    accs = {
        a.id: a.name
        for a in (
            await session.scalars(select(Account).where(Account.id.in_(acc_ids)))
        ).all()
    }
    return TransactionRead(
        id=tx.id,
        type=tx.type,
        source=tx.source,
        amount=tx.amount,
        currency=tx.currency,
        occurred_at=tx.occurred_at,
        description=tx.description,
        project_id=tx.project_id,
        counterparty=tx.counterparty,
        external_id=tx.external_id,
        created_at=tx.created_at,
        postings=[
            PostingRead(
                account_id=p.account_id,
                account_name=accs.get(p.account_id, ""),
                side=p.side,
                amount=p.amount,
            )
            for p in sorted(postings, key=lambda p: (p.side != "debit", p.account_id))
        ],
    )


# ---------- CRUD ----------


@router.post("", response_model=TransactionRead, status_code=status.HTTP_201_CREATED)
async def create_transaction(payload: TransactionCreate, ctx: AuthedSession):
    session, current = ctx
    if payload.type == "expense":
        tx = await ledger.create_expense(
            session,
            user_id=current.user.id,
            amount=payload.amount,
            account_id=payload.account_id,
            category_id=payload.category_id,
            occurred_at=payload.occurred_at,
            description=payload.description,
            counterparty=payload.counterparty,
        )
    else:  # income
        tx = await ledger.create_income(
            session,
            user_id=current.user.id,
            amount=payload.amount,
            account_id=payload.account_id,
            category_id=payload.category_id,
            occurred_at=payload.occurred_at,
            project_id=payload.project_id,
            description=payload.description,
            counterparty=payload.counterparty,
        )
    return await _hydrate(session, tx)


@router.post("/transfer", response_model=TransactionRead, status_code=status.HTTP_201_CREATED)
async def create_transfer(payload: TransferCreate, ctx: AuthedSession):
    session, current = ctx
    tx = await ledger.create_transfer(
        session,
        user_id=current.user.id,
        amount=payload.amount,
        from_account_id=payload.from_account_id,
        to_account_id=payload.to_account_id,
        occurred_at=payload.occurred_at,
        description=payload.description,
    )
    return await _hydrate(session, tx)


@router.get("/{tx_id}", response_model=TransactionRead)
async def get_transaction(tx_id: uuid.UUID, ctx: AuthedSession):
    session, _ = ctx
    tx = await session.scalar(select(Transaction).where(Transaction.id == tx_id))
    if tx is None:
        raise ApiError(404, "NOT_FOUND", "transaction not found")
    return await _hydrate(session, tx)


@router.patch("/{tx_id}", response_model=TransactionRead)
async def update_transaction(tx_id: uuid.UUID, payload: TransactionUpdate, ctx: AuthedSession):
    """Edit = delete-then-recreate inside a single DB transaction.

    Simpler than diffing postings; safe because the trigger is deferred until
    commit so the intermediate empty state never materializes externally.
    """
    session, current = ctx
    tx = await session.scalar(select(Transaction).where(Transaction.id == tx_id))
    if tx is None:
        raise ApiError(404, "NOT_FOUND", "transaction not found")

    fields = payload.model_dump(exclude_unset=True)

    if tx.type == "transfer":
        new_amount = fields.get("amount", tx.amount)
        new_occurred = fields.get("occurred_at", tx.occurred_at)
        old_postings = (
            await session.scalars(select(Posting).where(Posting.transaction_id == tx.id))
        ).all()
        old_from = next(p for p in old_postings if p.side == "credit").account_id
        old_to = next(p for p in old_postings if p.side == "debit").account_id
        new_from = fields.get("from_account_id", old_from)
        new_to = fields.get("to_account_id", old_to)

        await ledger.delete_transaction(session, user_id=current.user.id, tx_id=tx.id)
        new_tx = await ledger.create_transfer(
            session,
            user_id=current.user.id,
            amount=new_amount,
            from_account_id=new_from,
            to_account_id=new_to,
            occurred_at=new_occurred,
            description=fields.get("description", tx.description),
        )
        return await _hydrate(session, new_tx)

    if tx.type in ("expense", "income"):
        new_amount = fields.get("amount", tx.amount)
        new_occurred = fields.get("occurred_at", tx.occurred_at)
        new_desc = fields.get("description", tx.description)
        new_counterparty = fields.get("counterparty", tx.counterparty)
        new_project = fields.get("project_id", tx.project_id)
        # account/category resolution
        old_postings = (
            await session.scalars(select(Posting).where(Posting.transaction_id == tx.id))
        ).all()
        # Asset side is the non-category posting; we resolve via account type.
        old_asset_id = await _asset_posting_account_id(session, old_postings)
        old_category_acc_id = await _category_posting_account_id(session, old_postings)
        old_category_id = await _category_id_for_account(session, old_category_acc_id)
        new_account = fields.get("account_id", old_asset_id)
        new_category = fields.get("category_id", old_category_id)

        await ledger.delete_transaction(session, user_id=current.user.id, tx_id=tx.id)
        if tx.type == "expense":
            new_tx = await ledger.create_expense(
                session,
                user_id=current.user.id,
                amount=new_amount,
                account_id=new_account,
                category_id=new_category,
                occurred_at=new_occurred,
                description=new_desc,
                counterparty=new_counterparty,
            )
        else:
            new_tx = await ledger.create_income(
                session,
                user_id=current.user.id,
                amount=new_amount,
                account_id=new_account,
                category_id=new_category,
                occurred_at=new_occurred,
                project_id=new_project,
                description=new_desc,
                counterparty=new_counterparty,
            )
        return await _hydrate(session, new_tx)

    raise ApiError(422, "VALIDATION_ERROR", f"editing type={tx.type} not supported")


@router.delete("/{tx_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transaction(tx_id: uuid.UUID, ctx: AuthedSession):
    session, current = ctx
    await ledger.delete_transaction(session, user_id=current.user.id, tx_id=tx_id)
    return None


# ---------- Listing with filters + cursor pagination ----------


class TxListFilters(BaseModel):
    type: str | None = None
    account_id: uuid.UUID | None = None
    category_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    q: str | None = None


@router.get("", response_model=Page[TransactionRead])
async def list_transactions(
    ctx: AuthedSession,
    from_: datetime | None = Query(default=None, alias="from"),
    to: datetime | None = Query(default=None),
    type: str | None = Query(default=None, pattern="^(expense|income|transfer|adjustment|goal_topup|debt_payment)$"),
    account_id: uuid.UUID | None = None,
    category_id: uuid.UUID | None = None,
    project_id: uuid.UUID | None = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    limit: int = Query(default=20, ge=1, le=100),
    cursor: str | None = None,
):
    session, _ = ctx
    stmt = select(Transaction)

    if from_:
        stmt = stmt.where(Transaction.occurred_at >= from_)
    if to:
        stmt = stmt.where(Transaction.occurred_at < to)
    if type:
        stmt = stmt.where(Transaction.type == type)
    if project_id:
        stmt = stmt.where(Transaction.project_id == project_id)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(
            or_(Transaction.description.ilike(like), Transaction.counterparty.ilike(like))
        )

    # Filters that involve postings (account_id, category_id) — sub-select.
    if account_id or category_id:
        posting_stmt = select(Posting.transaction_id)
        if account_id:
            posting_stmt = posting_stmt.where(Posting.account_id == account_id)
        if category_id:
            posting_stmt = posting_stmt.join(Account, Account.id == Posting.account_id).where(
                Account.category_id == category_id
            )
        stmt = stmt.where(Transaction.id.in_(posting_stmt))

    if cursor:
        cur_ts, cur_id = decode_cursor(cursor)
        # Strictly less than to avoid re-emitting the cursor row.
        stmt = stmt.where(
            or_(
                Transaction.occurred_at < cur_ts,
                and_(Transaction.occurred_at == cur_ts, Transaction.id < cur_id),
            )
        )

    stmt = stmt.order_by(Transaction.occurred_at.desc(), Transaction.id.desc()).limit(limit + 1)
    rows = list((await session.scalars(stmt)).all())

    has_more = len(rows) > limit
    rows = rows[:limit]
    items = [await _hydrate(session, t) for t in rows]
    next_cursor = encode_cursor(rows[-1].occurred_at, rows[-1].id) if has_more and rows else None
    return Page(items=items, next_cursor=next_cursor)


# ---------- Internal posting → account-type helpers ----------


async def _asset_posting_account_id(session, postings) -> uuid.UUID:
    ids = [p.account_id for p in postings]
    accs = {
        a.id: a
        for a in (await session.scalars(select(Account).where(Account.id.in_(ids)))).all()
    }
    for p in postings:
        a = accs.get(p.account_id)
        if a is not None and a.type == "asset":
            return p.account_id
    raise ApiError(500, "INTERNAL", "asset posting not found")


async def _category_posting_account_id(session, postings) -> uuid.UUID:
    ids = [p.account_id for p in postings]
    accs = {
        a.id: a
        for a in (await session.scalars(select(Account).where(Account.id.in_(ids)))).all()
    }
    for p in postings:
        a = accs.get(p.account_id)
        if a is not None and a.type in ("expense", "income"):
            return p.account_id
    raise ApiError(500, "INTERNAL", "category posting not found")


async def _category_id_for_account(session, account_id: uuid.UUID) -> uuid.UUID:
    a = await session.scalar(select(Account).where(Account.id == account_id))
    if a is None or a.category_id is None:
        raise ApiError(500, "INTERNAL", "category linkage missing")
    return a.category_id
