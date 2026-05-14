"""Webhook contract tests: IP filter, idempotency, payment ingestion.

ЮKassa API itself is mocked — we never reach api.yookassa.ru from CI.
"""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from hisab.main import app

pytestmark = pytest.mark.asyncio

# Configure encryption key for the test process before any encrypt/decrypt call.
os.environ.setdefault(
    "INTEGRATION_ENC_KEY", "base64:" + "A" * 43 + "="  # 32 bytes of 0x00 = 43 chars b64
)


def _payment(payment_id: str, *, value: str = "1000.00", status: str = "succeeded") -> dict:
    return {
        "event": "payment.succeeded",
        "object": {
            "id": payment_id,
            "status": status,
            "amount": {"value": value, "currency": "RUB"},
            "captured_at": "2026-05-14T10:00:00Z",
            "description": "Braid VPN renewal",
            "recipient": {"account_id": "shop_42"},
        },
    }


async def _bootstrap_integration(client) -> tuple[str, str]:
    """Register a YooKassa integration; ЮKassa.register_webhook is mocked."""
    await client.get("/v1/auth/me")
    accounts = (await client.get("/v1/accounts")).json()
    psb_id = next(a for a in accounts if a["name"] == "ПСБ карта")["id"]
    with patch(
        "hisab.services.yookassa.register_webhook_for",
        new=AsyncMock(return_value="wh-1"),
    ):
        r = await client.post(
            "/v1/integrations/yookassa",
            json={
                "shop_id": "shop_42",
                "secret_key": "test_live_KEY",
                "target_account_id": psb_id,
            },
        )
        assert r.status_code == 201, r.text
    return psb_id, r.json()["id"]


async def test_forbidden_ip_returns_403(client_factory):
    async with client_factory(tg_id=900001) as c:
        await _bootstrap_integration(c)

    # Hit the webhook from an untrusted IP. No initData required.
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as raw:
        r = await raw.post(
            "/webhooks/yookassa",
            json=_payment("p1"),
            headers={"X-Forwarded-For": "10.0.0.1"},
        )
        body = r.json()
        assert r.status_code == 403, r.text
        assert body["error"]["code"] == "FORBIDDEN"


async def test_happy_path_ingests_payment(client_factory):
    async with client_factory(tg_id=900002) as c:
        await _bootstrap_integration(c)

    transport = ASGITransport(app=app)
    fake_payment = _payment("p_happy")
    with patch(
        "hisab.api.v1.webhooks.yk.YooKassaClient",
    ) as mock_cls:
        mock_instance = AsyncMock()
        mock_instance.get_payment = AsyncMock(return_value=fake_payment["object"])
        mock_instance.aclose = AsyncMock()
        mock_cls.return_value.__aenter__.return_value = mock_instance
        mock_cls.return_value.__aexit__.return_value = None
        async with AsyncClient(transport=transport, base_url="http://test") as raw:
            r = await raw.post(
                "/webhooks/yookassa",
                json=fake_payment,
                headers={"X-Forwarded-For": "185.71.76.5"},
            )
            assert r.status_code == 200, r.text

    # Now confirm the transaction landed.
    async with client_factory(tg_id=900002) as c2:
        await c2.get("/v1/auth/me")
        feed = (await c2.get("/v1/transactions?type=income")).json()
        assert len(feed["items"]) == 1
        tx = feed["items"][0]
        assert tx["amount"] == "1000.00"
        assert tx["source"] == "yookassa"
        assert tx["external_id"] == "p_happy"


async def test_duplicate_webhook_is_idempotent(client_factory):
    async with client_factory(tg_id=900003) as c:
        await _bootstrap_integration(c)

    transport = ASGITransport(app=app)
    fake_payment = _payment("p_dup")

    async def fire():
        with patch("hisab.api.v1.webhooks.yk.YooKassaClient") as mock_cls:
            mock_instance = AsyncMock()
            mock_instance.get_payment = AsyncMock(return_value=fake_payment["object"])
            mock_instance.aclose = AsyncMock()
            mock_cls.return_value.__aenter__.return_value = mock_instance
            mock_cls.return_value.__aexit__.return_value = None
            async with AsyncClient(transport=transport, base_url="http://test") as raw:
                return await raw.post(
                    "/webhooks/yookassa",
                    json=fake_payment,
                    headers={"X-Forwarded-For": "185.71.76.5"},
                )

    r1 = await fire()
    r2 = await fire()
    assert r1.status_code == 200
    assert r2.status_code == 200

    async with client_factory(tg_id=900003) as c2:
        await c2.get("/v1/auth/me")
        feed = (await c2.get("/v1/transactions?type=income")).json()
        # Exactly one tx, even though the webhook fired twice.
        assert len(feed["items"]) == 1


async def test_non_succeeded_payment_is_skipped(client_factory):
    async with client_factory(tg_id=900004) as c:
        await _bootstrap_integration(c)

    transport = ASGITransport(app=app)
    fake = _payment("p_pending", status="pending")
    with patch("hisab.api.v1.webhooks.yk.YooKassaClient") as mock_cls:
        mock_instance = AsyncMock()
        mock_instance.get_payment = AsyncMock(return_value=fake["object"])
        mock_instance.aclose = AsyncMock()
        mock_cls.return_value.__aenter__.return_value = mock_instance
        mock_cls.return_value.__aexit__.return_value = None
        async with AsyncClient(transport=transport, base_url="http://test") as raw:
            r = await raw.post(
                "/webhooks/yookassa",
                json=fake,
                headers={"X-Forwarded-For": "185.71.76.5"},
            )
            assert r.status_code == 200

    async with client_factory(tg_id=900004) as c2:
        await c2.get("/v1/auth/me")
        feed = (await c2.get("/v1/transactions?type=income")).json()
        assert len(feed["items"]) == 0
