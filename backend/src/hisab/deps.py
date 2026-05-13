"""FastAPI dependencies: auth + RLS-scoped DB session.

The full user-upsert + `SET LOCAL app.user_id` flow lands in Sprint 1
together with the data model. For Sprint 0 we expose `current_init_data`
which returns the verified Telegram identity only.
"""

from __future__ import annotations

from fastapi import Header

from hisab.config import get_settings
from hisab.errors import ApiError
from hisab.security.init_data import InitData, InitDataError, verify_init_data


async def current_init_data(authorization: str = Header(...)) -> InitData:
    if not authorization.lower().startswith("tma "):
        raise ApiError(401, "UNAUTHORIZED", "missing or malformed Authorization header")

    raw = authorization[4:].strip()
    settings = get_settings()
    try:
        return verify_init_data(
            raw,
            settings.bot_token,
            max_age_sec=settings.init_data_ttl_sec,
        )
    except InitDataError as exc:
        msg = str(exc)
        code = "INIT_DATA_EXPIRED" if "expired" in msg else "UNAUTHORIZED"
        raise ApiError(401, code, msg) from exc
