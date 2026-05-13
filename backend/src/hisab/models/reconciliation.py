from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import Computed, ForeignKey, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from hisab.db import Base
from hisab.models._types import TimestampTz, UuidPK


class Reconciliation(Base):
    __tablename__ = "reconciliations"

    id: Mapped[UuidPK]
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("accounts.id", ondelete="CASCADE"),
        nullable=False,
    )
    expected: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    actual: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    delta: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), Computed("actual - expected", persisted=True)
    )
    adjustment_tx_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("transactions.id", ondelete="SET NULL"),
        nullable=True,
    )
    note: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[TimestampTz]
