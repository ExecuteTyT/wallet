from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import Field

from hisab.schemas._base import ApiModel


class YooKassaIntegrationCreate(ApiModel):
    shop_id: str = Field(min_length=1, max_length=64)
    secret_key: str = Field(min_length=1, max_length=200)
    target_account_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None


class IntegrationRead(ApiModel):
    id: uuid.UUID
    kind: str
    is_active: bool
    target_account_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    last_sync_at: datetime | None = None
    created_at: datetime
    # Surface a tiny preview so the UI can show "shop ****1234" without
    # forcing the user to re-enter on every visit.
    shop_id_masked: str | None = None
