from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from hisab.schemas._base import ApiModel, Money
from hisab.schemas.account import AccountRead
from hisab.schemas.transaction import TransactionRead


class IncomeExpenseRead(ApiModel):
    income: Money
    expense: Money
    save_rate: Decimal  # 0..1 with 4 dp, not money


class DashboardRead(ApiModel):
    free_money: Money
    month: IncomeExpenseRead
    accounts: list[AccountRead]
    recent_transactions: list[TransactionRead]


class CategoryBucketRead(ApiModel):
    category_id: uuid.UUID | None
    name: str
    color: str | None
    total: Money


class ProjectBucketRead(ApiModel):
    project_id: uuid.UUID | None
    code: str | None
    name: str
    color: str | None
    total: Money


class TimelinePointRead(ApiModel):
    period: str
    income: Money
    expense: Money


class BalancePointRead(ApiModel):
    date: str
    balance: Money


class PeriodRead(ApiModel):
    start: datetime
    end: datetime
