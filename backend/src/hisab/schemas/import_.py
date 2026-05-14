from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import Field

from hisab.schemas._base import ApiModel, Money


class ImportPreviewRow(ApiModel):
    index: int
    cells: dict[str, Any]
    raw: list[Any]


class ImportPreviewResponse(ApiModel):
    encoding: str
    delimiter: str
    headers: list[str]
    rows: list[ImportPreviewRow]
    suggested_mapping: dict[str, str]
    filename: str


class CommitRowIn(ApiModel):
    date: datetime
    amount: Decimal = Field(gt=0)
    description: str | None = None
    counterparty: str | None = None
    kind: Literal["expense", "income", "skip"]
    category_id: uuid.UUID | None = None


class ImportCommitBody(ApiModel):
    filename: str
    account_id: uuid.UUID
    dedupe: bool = True
    rows: list[CommitRowIn]


class ImportCommitResponse(ApiModel):
    imported: int
    skipped: int
    errors: list[str]


class ReconcileBody(ApiModel):
    actual: Decimal = Field(ge=0)
    delta_category_id: uuid.UUID | None = None
    note: str | None = None


class ReconcileResponse(ApiModel):
    expected: Money
    actual: Money
    delta: Money
    adjustment_tx_id: uuid.UUID | None
    reconciliation_id: uuid.UUID
