from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import Field

from hisab.schemas._base import ApiModel, Money

GoalStatusStr = Literal["active", "completed", "cancelled"]


class GoalCreate(ApiModel):
    name: str = Field(min_length=1, max_length=80)
    target_amount: Decimal = Field(gt=0)
    target_date: date | None = None
    icon: str | None = None
    color: str | None = None


class GoalUpdate(ApiModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    target_amount: Decimal | None = Field(default=None, gt=0)
    target_date: date | None = None
    status: GoalStatusStr | None = None
    icon: str | None = None
    color: str | None = None


class GoalRead(ApiModel):
    id: uuid.UUID
    envelope_account_id: uuid.UUID
    name: str
    target_amount: Money
    target_date: date | None = None
    status: GoalStatusStr
    icon: str | None = None
    color: str | None = None
    current_balance: Money
    created_at: datetime


class GoalProgressRead(ApiModel):
    current: Money
    target: Money
    percent: Decimal
    eta_months: int | None
    avg_monthly: Money


class TopupBody(ApiModel):
    amount: Decimal = Field(gt=0)
    from_account_id: uuid.UUID
    description: str | None = None


class WithdrawBody(ApiModel):
    amount: Decimal = Field(gt=0)
    to_account_id: uuid.UUID
    description: str | None = None
