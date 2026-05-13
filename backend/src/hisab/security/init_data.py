"""Telegram Mini App `initData` verification.

Spec: https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app

Algorithm:
1. Parse the query-string into key/value pairs.
2. Remove the `hash` field; sort the rest by key; join as
   `<k>=<v>\\n<k>=<v>...` (NOTE: newline separator, NOT `&`).
3. Derive `secret_key = HMAC_SHA256(key=b"WebAppData", msg=BOT_TOKEN)`.
4. Compute `calc_hash = HMAC_SHA256(key=secret_key, msg=data_check_string)` (hex).
5. Constant-time compare `calc_hash` with received `hash`.
6. Reject if `auth_date` is older than `max_age_sec`.
"""

from __future__ import annotations

import hmac
import json
import time
from dataclasses import dataclass
from hashlib import sha256
from typing import Any
from urllib.parse import parse_qsl


class InitDataError(Exception):
    """Raised when initData fails validation."""


@dataclass(frozen=True, slots=True)
class TelegramUser:
    id: int
    first_name: str
    last_name: str | None
    username: str | None
    language_code: str | None
    is_premium: bool

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TelegramUser:
        try:
            return cls(
                id=int(data["id"]),
                first_name=str(data.get("first_name", "")),
                last_name=data.get("last_name"),
                username=data.get("username"),
                language_code=data.get("language_code"),
                is_premium=bool(data.get("is_premium", False)),
            )
        except (KeyError, ValueError, TypeError) as exc:
            raise InitDataError(f"invalid user payload: {exc}") from exc


@dataclass(frozen=True, slots=True)
class InitData:
    user: TelegramUser
    auth_date: int
    query_id: str | None
    raw: dict[str, str]


def verify_init_data(
    raw: str,
    bot_token: str,
    *,
    max_age_sec: int = 300,
    now: float | None = None,
) -> InitData:
    """Verify a Telegram WebApp `initData` query string.

    Returns parsed `InitData` on success; raises `InitDataError` otherwise.
    """
    if not raw:
        raise InitDataError("initData is empty")

    try:
        pairs = dict(parse_qsl(raw, strict_parsing=True, keep_blank_values=True))
    except ValueError as exc:
        raise InitDataError(f"malformed query string: {exc}") from exc

    received_hash = pairs.pop("hash", None)
    if not received_hash:
        raise InitDataError("hash missing")

    auth_date_raw = pairs.get("auth_date")
    if not auth_date_raw:
        raise InitDataError("auth_date missing")
    try:
        auth_date = int(auth_date_raw)
    except ValueError as exc:
        raise InitDataError("auth_date is not an integer") from exc

    current = now if now is not None else time.time()
    if current - auth_date > max_age_sec:
        raise InitDataError("auth_date expired")
    # Future-dated initData by more than the tolerance is also suspicious.
    if auth_date - current > max_age_sec:
        raise InitDataError("auth_date in the future")

    # Build data-check-string: keys sorted, joined by '\n' as `k=v`.
    data_check_string = "\n".join(f"{k}={pairs[k]}" for k in sorted(pairs))

    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), sha256).digest()
    calc_hash = hmac.new(secret_key, data_check_string.encode("utf-8"), sha256).hexdigest()

    if not hmac.compare_digest(calc_hash, received_hash):
        raise InitDataError("hash mismatch")

    user_field = pairs.get("user")
    if not user_field:
        raise InitDataError("user payload missing")
    try:
        user_dict = json.loads(user_field)
    except json.JSONDecodeError as exc:
        raise InitDataError(f"user payload not valid JSON: {exc}") from exc
    if not isinstance(user_dict, dict):
        raise InitDataError("user payload is not an object")

    user = TelegramUser.from_dict(user_dict)
    return InitData(
        user=user,
        auth_date=auth_date,
        query_id=pairs.get("query_id"),
        raw=pairs,
    )


def build_init_data(
    bot_token: str,
    *,
    user: dict[str, Any],
    auth_date: int | None = None,
    query_id: str = "test-query-id",
    extra: dict[str, str] | None = None,
) -> str:
    """Test helper: produce a signed initData string for a fake user.

    NOT FOR PRODUCTION. Used only by `tests/`.
    """
    from urllib.parse import urlencode

    payload = {
        "auth_date": str(auth_date if auth_date is not None else int(time.time())),
        "query_id": query_id,
        "user": json.dumps(user, separators=(",", ":"), ensure_ascii=False),
    }
    if extra:
        payload.update(extra)
    data_check_string = "\n".join(f"{k}={payload[k]}" for k in sorted(payload))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), sha256).digest()
    h = hmac.new(secret_key, data_check_string.encode("utf-8"), sha256).hexdigest()
    payload["hash"] = h
    return urlencode(payload)
