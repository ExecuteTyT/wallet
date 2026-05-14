from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import Field

from hisab.schemas._base import ApiModel, Money

TxTypeStr = Literal["expense", "income", "transfer", "adjustment", "goal_topup", "debt_payment"]
TxSourceStr = Literal[
    "manual", "yookassa", "import_csv", "import_pdf", "reconciliation", "recurring"
]
PostingSideStr = Literal["debit", "credit"]


class TransactionCreate(ApiModel):
    type: Literal["expense", "income"]
    amount: Decimal = Field(gt=0)
    occurred_at: datetime
    account_id: uuid.UUID
    category_id: uuid.UUID
    description: str | None = None
    project_id: uuid.UUID | None = None
    counterparty: str | None = None


class TransferCreate(ApiModel):
    amount: Decimal = Field(gt=0)
    occurred_at: datetime
    from_account_id: uuid.UUID
    to_account_id: uuid.UUID
    description: str | None = None


class TransactionUpdate(ApiModel):
    amount: Decimal | None = Field(default=None, gt=0)
    occurred_at: datetime | None = None
    account_id: uuid.UUID | None = None
    category_id: uuid.UUID | None = None
    description: str | None = None
    project_id: uuid.UUID | None = None
    counterparty: str | None = None
    # For transfers only:
    from_account_id: uuid.UUID | None = None
    to_account_id: uuid.UUID | None = None


class PostingRead(ApiModel):
    account_id: uuid.UUID
    account_name: str
    side: PostingSideStr
    amount: Money


class TransactionRead(ApiModel):
    id: uuid.UUID
    type: TxTypeStr
    source: TxSourceStr
    amount: Money
    currency: str
    occurred_at: datetime
    description: str | None = None
    project_id: uuid.UUID | None = None
    counterparty: str | None = None
    external_id: str | None = None
    created_at: datetime
    postings: list[PostingRead]
