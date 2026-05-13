from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CHAR, Boolean, ForeignKey, Integer, Numeric, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from hisab.db import Base
from hisab.models._types import TimestampTz, UuidPK
from hisab.models.enums import account_subtype_enum, account_type_enum


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[UuidPK]
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    type: Mapped[str] = mapped_column(account_type_enum, nullable=False)
    subtype: Mapped[str | None] = mapped_column(account_subtype_enum, nullable=True)
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("categories.id", ondelete="SET NULL"),
        nullable=True,
    )
    currency: Mapped[str] = mapped_column(CHAR(3), server_default=text("'RUB'"), default="RUB")
    opening_balance: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), server_default=text("0"), default=Decimal("0")
    )
    current_balance: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), server_default=text("0"), default=Decimal("0")
    )
    goal_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    counterparty: Mapped[str | None] = mapped_column(String, nullable=True)
    is_archived: Mapped[bool] = mapped_column(
        Boolean, server_default=text("false"), default=False
    )
    sort_order: Mapped[int] = mapped_column(Integer, server_default=text("0"), default=0)
    created_at: Mapped[TimestampTz]
    updated_at: Mapped[datetime] = mapped_column(server_default=text("now()"))
