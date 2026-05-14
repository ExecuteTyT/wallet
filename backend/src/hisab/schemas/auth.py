from __future__ import annotations

from hisab.schemas._base import ApiModel
from hisab.schemas.user import UserRead


class AuthMeResponse(ApiModel):
    user: UserRead
    is_new: bool
    accounts_count: int
    onboarded: bool


class UserSettingsUpdate(ApiModel):
    """Partial update of `users.settings` JSONB. Only known keys are merged."""

    onboarded: bool | None = None
