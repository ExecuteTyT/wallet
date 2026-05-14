"""Opaque cursor pagination for time-ordered feeds.

Cursors encode `(occurred_at_iso, id)` as base64-urlsafe. They are opaque to
clients and stable across schema-compatible code changes.
"""

from __future__ import annotations

import base64
import json
import uuid
from datetime import datetime

from pydantic import BaseModel

from hisab.errors import ApiError


def encode_cursor(occurred_at: datetime, item_id: uuid.UUID) -> str:
    payload = json.dumps([occurred_at.isoformat(), str(item_id)], separators=(",", ":"))
    return base64.urlsafe_b64encode(payload.encode()).decode().rstrip("=")


def decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        padding = "=" * (-len(cursor) % 4)
        raw = base64.urlsafe_b64decode((cursor + padding).encode()).decode()
        ts, item_id = json.loads(raw)
        return datetime.fromisoformat(ts), uuid.UUID(item_id)
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise ApiError(422, "VALIDATION_ERROR", "invalid cursor") from exc


class Page[T](BaseModel):
    items: list[T]
    next_cursor: str | None = None
