from __future__ import annotations

import uuid

from hisab.schemas._base import ApiModel


class UserRead(ApiModel):
    id: uuid.UUID
    tg_id: int
    first_name: str | None = None
    last_name: str | None = None
    language_code: str | None = None
