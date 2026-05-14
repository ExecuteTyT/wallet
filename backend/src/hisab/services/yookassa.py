"""ЮKassa client + payment-handling logic.

Docs:
- https://yookassa.ru/developers/api
- https://yookassa.ru/developers/using-api/webhooks
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any

import httpx
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from hisab.errors import ApiError
from hisab.models import Account, Category, Integration, User
from hisab.models.enums import AccountType, TxSource
from hisab.services import ledger
from hisab.services.crypto import decrypt_json, encrypt_json

log = logging.getLogger(__name__)

BASE_URL = "https://api.yookassa.ru/v3"


@dataclass(frozen=True, slots=True)
class YooKassaCreds:
    shop_id: str
    secret_key: str


class YooKassaClient:
    """Thin httpx wrapper. Caller owns retries beyond network errors."""

    def __init__(self, creds: YooKassaCreds, *, timeout: float = 10.0) -> None:
        self._client = httpx.AsyncClient(
            base_url=BASE_URL,
            auth=(creds.shop_id, creds.secret_key),
            timeout=timeout,
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> YooKassaClient:
        return self

    async def __aexit__(self, *_exc) -> None:
        await self.aclose()

    async def list_webhooks(self) -> list[dict[str, Any]]:
        r = await self._client.get("/webhooks")
        r.raise_for_status()
        return r.json().get("items", [])

    async def delete_webhook(self, webhook_id: str) -> None:
        r = await self._client.delete(f"/webhooks/{webhook_id}")
        if r.status_code not in (200, 204):
            r.raise_for_status()

    async def create_webhook(self, *, event: str, url: str) -> dict[str, Any]:
        r = await self._client.post(
            "/webhooks",
            json={"event": event, "url": url},
            headers={"Idempotence-Key": str(uuid.uuid4())},
        )
        r.raise_for_status()
        return r.json()

    async def get_payment(self, payment_id: str) -> dict[str, Any]:
        r = await self._client.get(f"/payments/{payment_id}")
        r.raise_for_status()
        return r.json()

    async def list_payments_since(self, since: datetime) -> list[dict[str, Any]]:
        params = {"created_at.gte": since.isoformat(), "limit": 100}
        items: list[dict[str, Any]] = []
        cursor: str | None = None
        for _ in range(20):  # safety: at most 2000 payments per catchup
            if cursor:
                params["cursor"] = cursor
            r = await self._client.get("/payments", params=params)
            r.raise_for_status()
            body = r.json()
            items.extend(body.get("items", []))
            cursor = body.get("next_cursor")
            if not cursor:
                break
        return items


async def register_webhook_for(integration: Integration, *, webhook_url: str) -> str:
    """Replace any existing payment.succeeded webhook on the shop."""
    creds = creds_from_integration(integration)
    async with YooKassaClient(creds) as client:
        for w in await client.list_webhooks():
            if w.get("event") == "payment.succeeded":
                try:
                    await client.delete_webhook(w["id"])
                except httpx.HTTPError as e:
                    log.warning("failed to delete existing webhook %s: %s", w["id"], e)
        created = await client.create_webhook(event="payment.succeeded", url=webhook_url)
        return str(created.get("id", ""))


def creds_from_integration(integration: Integration) -> YooKassaCreds:
    data = decrypt_json(integration.config_encrypted)
    return YooKassaCreds(shop_id=str(data["shop_id"]), secret_key=str(data["secret_key"]))


def encrypt_creds(shop_id: str, secret_key: str) -> bytes:
    return encrypt_json({"shop_id": shop_id, "secret_key": secret_key})


# ---------- Payment ingestion ----------


async def handle_payment(
    session: AsyncSession,
    *,
    integration: Integration,
    payment: dict[str, Any],
    fallback_income_category_id: uuid.UUID | None = None,
) -> bool:
    """Insert a transaction for a successful payment. Returns True if inserted.

    Idempotent on `(user_id, source='yookassa', external_id=payment.id)` —
    the DB UNIQUE constraint catches duplicates.
    """
    if payment.get("status") != "succeeded":
        return False
    payment_id = str(payment["id"])

    amount_obj = payment.get("amount") or {}
    raw_amount = str(amount_obj.get("value") or "0")
    amount = Decimal(raw_amount).quantize(Decimal("0.01"))
    if amount <= 0:
        return False

    target_account_id = integration.target_account_id
    if target_account_id is None:
        target_account_id = await _default_asset_account(session, integration.user_id)
    if target_account_id is None:
        raise ApiError(500, "INTERNAL", "no asset account to credit")

    category_id = fallback_income_category_id or await _income_category_for(
        session, integration.user_id, fallback_name="Зарплата/гонорар"
    )
    if category_id is None:
        raise ApiError(500, "INTERNAL", "no income category available")

    captured_at = _parse_yk_datetime(payment.get("captured_at") or payment.get("created_at"))

    try:
        await ledger.create_income(
            session,
            user_id=integration.user_id,
            amount=amount,
            account_id=target_account_id,
            category_id=category_id,
            occurred_at=captured_at,
            project_id=integration.project_id,
            description=payment.get("description") or "ЮKassa",
            source=TxSource.yookassa,
            external_id=payment_id,
            counterparty=(payment.get("payment_method") or {}).get("title"),
        )
    except Exception as exc:  # likely UNIQUE violation on duplicate webhook
        msg = str(exc).lower()
        if "duplicate" in msg or "unique" in msg:
            return False
        raise
    return True


async def _default_asset_account(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID | None:
    stmt = (
        select(Account.id)
        .where(
            Account.user_id == user_id,
            Account.type == AccountType.asset.value,
            Account.is_archived.is_(False),
        )
        .order_by(Account.sort_order, Account.created_at)
        .limit(1)
    )
    return await session.scalar(stmt)


async def _income_category_for(
    session: AsyncSession, user_id: uuid.UUID, *, fallback_name: str
) -> uuid.UUID | None:
    cat = await session.scalar(
        select(Category.id).where(
            Category.user_id == user_id,
            Category.kind == "income",
            Category.name == fallback_name,
        )
    )
    if cat is not None:
        return cat
    return await session.scalar(
        select(Category.id)
        .where(Category.user_id == user_id, Category.kind == "income")
        .order_by(Category.sort_order)
        .limit(1)
    )


def _parse_yk_datetime(s: str | None) -> datetime:
    if not s:
        from datetime import UTC

        return datetime.now(UTC)
    # YooKassa returns RFC3339; fromisoformat handles +00:00 since 3.11.
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    return datetime.fromisoformat(s)


async def active_integrations(
    session: AsyncSession, *, kind: str = "yookassa"
) -> list[Integration]:
    """Worker helper: enumerate active integrations regardless of RLS user."""
    stmt = select(Integration).where(
        Integration.kind == kind, Integration.is_active.is_(True)
    )
    return list((await session.scalars(stmt)).all())


async def set_app_user_for(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Worker helper: scope RLS to a specific user. Mirrors deps._set_app_user_id."""
    await session.execute(
        text("SELECT set_config('app.user_id', :uid, true)").bindparams(uid=str(user_id))
    )


async def get_user(session: AsyncSession, user_id: uuid.UUID) -> User | None:
    """Worker helper: fetch a user bypassing RLS by running in superuser context.

    In our setup the API role is the table owner and policies are not FORCED on
    the workers' connection. If that changes, the catchup job needs a
    different mechanism (e.g. a service role + explicit set_config).
    """
    return await session.scalar(select(User).where(User.id == user_id))
