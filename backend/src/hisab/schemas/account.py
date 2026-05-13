from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Literal

from pydantic import Field

from hisab.schemas._base import ApiModel

AccountTypeStr = Literal["asset", "liability", "equity", "income", "expense", "envelope"]
AccountSubtypeStr = Literal[
    "bank", "cash", "card", "debt_owed_to_me", "debt_i_owe", "goal", "category"
]


class AccountCreate(ApiModel):
    name: str = Field(min_length=1, max_length=120)
    type: AccountTypeStr
    subtype: AccountSubtypeStr | None = None
    opening_balance: Decimal = Field(default=Decimal("0"), ge=0)
    currency: str = Field(default="RUB", min_length=3, max_length=3)
    counterparty: str | None = None
    sort_order: int = 0


class AccountUpdate(ApiModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    subtype: AccountSubtypeStr | None = None
    opening_balance: Decimal | None = Field(default=None, ge=0)
    counterparty: str | None = None
    sort_order: int | None = None
    is_archived: bool | None = None


class AccountRead(ApiModel):
    id: uuid.UUID
    name: str
    type: AccountTypeStr
    subtype: AccountSubtypeStr | None = None
    currency: str
    opening_balance: Decimal
    current_balance: Decimal
    counterparty: str | None = None
    is_archived: bool
    sort_order: int


class BalanceRead(ApiModel):
    opening: Decimal
    current: Decimal
    expected: Decimal
