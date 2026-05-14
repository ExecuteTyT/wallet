from __future__ import annotations

import time

import pytest

from hisab.security.init_data import (
    InitDataError,
    build_init_data,
    verify_init_data,
)


def test_valid_init_data_parses(bot_token: str, sample_user: dict) -> None:
    raw = build_init_data(bot_token, user=sample_user)
    data = verify_init_data(raw, bot_token)
    assert data.user.id == 12345
    assert data.user.first_name == "Ali"
    assert data.user.username == "ali_tester"
    assert data.user.language_code == "ru"


def test_expired_auth_date_is_rejected(bot_token: str, sample_user: dict) -> None:
    old = int(time.time()) - 3600
    raw = build_init_data(bot_token, user=sample_user, auth_date=old)
    with pytest.raises(InitDataError, match="expired"):
        verify_init_data(raw, bot_token, max_age_sec=300)


def test_hash_mismatch_is_rejected(bot_token: str, sample_user: dict) -> None:
    raw = build_init_data(bot_token, user=sample_user)
    tampered = raw.replace("Ali", "Eve") if "Ali" in raw else raw + "&extra=1"
    # Re-insert a fake hash if substitution didn't change the hash field directly.
    if tampered == raw:
        tampered = raw + "&extra=1"
    with pytest.raises(InitDataError):
        verify_init_data(tampered, bot_token)


def test_missing_hash_is_rejected(bot_token: str, sample_user: dict) -> None:
    raw = build_init_data(bot_token, user=sample_user)
    pairs = [p for p in raw.split("&") if not p.startswith("hash=")]
    with pytest.raises(InitDataError, match="hash missing"):
        verify_init_data("&".join(pairs), bot_token)


def test_missing_user_is_rejected(bot_token: str) -> None:
    # Sign a payload that has no `user` field.
    import hmac
    import json
    from hashlib import sha256
    from urllib.parse import urlencode

    payload = {
        "auth_date": str(int(time.time())),
        "query_id": "abc",
    }
    data_check_string = "\n".join(f"{k}={payload[k]}" for k in sorted(payload))
    secret = hmac.new(b"WebAppData", bot_token.encode(), sha256).digest()
    payload["hash"] = hmac.new(secret, data_check_string.encode(), sha256).hexdigest()
    raw = urlencode(payload)

    with pytest.raises(InitDataError, match="user payload missing"):
        verify_init_data(raw, bot_token)
    # Silence unused-import warnings for the helper symbols above.
    _ = json


def test_unicode_first_name_roundtrips(bot_token: str) -> None:
    user = {"id": 99, "first_name": "Али 👋", "language_code": "ru"}
    raw = build_init_data(bot_token, user=user)
    data = verify_init_data(raw, bot_token)
    assert data.user.first_name == "Али 👋"


def test_empty_raw_is_rejected(bot_token: str) -> None:
    with pytest.raises(InitDataError, match="empty"):
        verify_init_data("", bot_token)
