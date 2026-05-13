"""Shared column type aliases."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from sqlalchemy import DateTime, Numeric, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import mapped_column

UuidPK = Annotated[
    uuid.UUID,
    mapped_column(UUID(as_uuid=True), primary_key=True, server_default=text("uuid_generate_v4()")),
]

UuidFK = Annotated[uuid.UUID, mapped_column(UUID(as_uuid=True))]

Money = Annotated[Decimal, mapped_column(Numeric(18, 2))]

TimestampTz = Annotated[
    datetime,
    mapped_column(DateTime(timezone=True), server_default=text("now()")),
]

JsonbDict = Annotated[dict, mapped_column(JSONB, server_default=text("'{}'::jsonb"))]
