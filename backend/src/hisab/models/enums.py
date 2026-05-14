"""Enum types. SQL types are created by Alembic migration 0001."""

from __future__ import annotations

import enum

from sqlalchemy.dialects.postgresql import ENUM


class AccountType(enum.StrEnum):
    asset = "asset"
    liability = "liability"
    equity = "equity"
    income = "income"
    expense = "expense"
    envelope = "envelope"


class AccountSubtype(enum.StrEnum):
    bank = "bank"
    cash = "cash"
    card = "card"
    debt_owed_to_me = "debt_owed_to_me"
    debt_i_owe = "debt_i_owe"
    goal = "goal"
    category = "category"


class TxType(enum.StrEnum):
    expense = "expense"
    income = "income"
    transfer = "transfer"
    adjustment = "adjustment"
    goal_topup = "goal_topup"
    debt_payment = "debt_payment"


class TxSource(enum.StrEnum):
    manual = "manual"
    yookassa = "yookassa"
    import_csv = "import_csv"
    import_pdf = "import_pdf"
    reconciliation = "reconciliation"
    recurring = "recurring"


class PostingSide(enum.StrEnum):
    debit = "debit"
    credit = "credit"


class GoalStatus(enum.StrEnum):
    active = "active"
    completed = "completed"
    cancelled = "cancelled"


# SQLAlchemy column types. create_type=False — the migration owns the DB type.
def pg_enum(enum_cls: type[enum.Enum], name: str) -> ENUM:
    return ENUM(
        enum_cls,
        name=name,
        values_callable=lambda e: [m.value for m in e],
        create_type=False,
        native_enum=True,
    )


account_type_enum = pg_enum(AccountType, "account_type")
account_subtype_enum = pg_enum(AccountSubtype, "account_subtype")
tx_type_enum = pg_enum(TxType, "tx_type")
tx_source_enum = pg_enum(TxSource, "tx_source")
posting_side_enum = pg_enum(PostingSide, "posting_side")
goal_status_enum = pg_enum(GoalStatus, "goal_status")
