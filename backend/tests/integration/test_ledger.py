"""Ledger smoke tests: balanced postings + trigger correctness."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from hisab.models import Account, Posting, Transaction, User
from hisab.services.ledger import create_expense

pytestmark = pytest.mark.asyncio


async def _bootstrap_user_in_db(session_factory, tg_id: int = 50001) -> User:
    from hisab.services.onboarding import bootstrap_user

    async with session_factory() as session:
        user = User(tg_id=tg_id, first_name="Ledger", language_code="ru")
        session.add(user)
        await session.flush()
        await session.execute(
            text("SELECT set_config('app.user_id', :uid, true)").bindparams(uid=str(user.id))
        )
        await bootstrap_user(session, user)
        await session.commit()
        return user


async def test_create_expense_creates_balanced_postings(session_factory, clean_db):
    user = await _bootstrap_user_in_db(session_factory)

    async with session_factory() as session:
        await session.execute(
            text("SELECT set_config('app.user_id', :uid, true)").bindparams(uid=str(user.id))
        )
        psb = await session.scalar(select(Account).where(Account.name == "ПСБ карта"))
        from hisab.models import Category as _Cat

        category_id = await session.scalar(
            select(_Cat.id).where(_Cat.name == "Продукты", _Cat.user_id == user.id)
        )
        assert psb is not None and category_id is not None
        tx = await create_expense(
            session,
            user_id=user.id,
            amount=Decimal("350.00"),
            account_id=psb.id,
            category_id=category_id,
            occurred_at=datetime(2026, 5, 13, 12, 0, tzinfo=UTC),
            description="Магнит",
        )
        await session.commit()
        tx_id = tx.id

    async with session_factory() as session:
        await session.execute(
            text("SELECT set_config('app.user_id', :uid, true)").bindparams(uid=str(user.id))
        )
        postings = (
            await session.scalars(select(Posting).where(Posting.transaction_id == tx_id))
        ).all()
        assert len(postings) == 2
        debits = sum(p.amount for p in postings if p.side == "debit")
        credits = sum(p.amount for p in postings if p.side == "credit")
        assert debits == credits == Decimal("350.00")

        # PSB balance should have dropped by 350.
        psb = await session.scalar(select(Account).where(Account.name == "ПСБ карта"))
        assert psb.current_balance == Decimal("-350.00")


async def test_unbalanced_postings_rejected(session_factory, clean_db):
    """Insert mismatched postings raw → commit must fail by trigger."""
    user = await _bootstrap_user_in_db(session_factory, tg_id=50002)

    async with session_factory() as session:
        await session.execute(
            text("SELECT set_config('app.user_id', :uid, true)").bindparams(uid=str(user.id))
        )
        psb = await session.scalar(select(Account).where(Account.name == "ПСБ карта"))
        tx = Transaction(
            user_id=user.id,
            type="expense",
            amount=Decimal("100"),
            occurred_at=datetime.now(UTC),
        )
        session.add(tx)
        await session.flush()
        # Intentionally unbalanced.
        session.add(
            Posting(transaction_id=tx.id, account_id=psb.id, side="debit", amount=Decimal("100"))
        )
        with pytest.raises(DBAPIError, match="unbalanced"):
            await session.commit()
