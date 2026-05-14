"""Account reconciliation: delta absorbed as income/expense; zero-delta still logs."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

pytestmark = pytest.mark.asyncio


async def _bootstrap(client):
    await client.get("/v1/auth/me")
    accounts = (await client.get("/v1/accounts")).json()
    psb = next(a for a in accounts if a["name"] == "ПСБ карта")["id"]
    cats_exp = (await client.get("/v1/categories?kind=expense")).json()
    cats_inc = (await client.get("/v1/categories?kind=income")).json()
    other_exp = next(c for c in cats_exp if c["name"] == "Прочее")["id"]
    other_inc = next(c for c in cats_inc if c["name"] == "Прочее")["id"]
    salary = next(c for c in cats_inc if c["name"] == "Зарплата/гонорар")["id"]
    return psb, other_exp, other_inc, salary


async def _seed_psb_balance(client, psb: str, salary: str, amount: str) -> None:
    r = await client.post(
        "/v1/transactions",
        json={
            "type": "income",
            "amount": amount,
            "occurred_at": datetime.now(UTC).isoformat(),
            "account_id": psb,
            "category_id": salary,
        },
    )
    assert r.status_code == 201, r.text


async def test_zero_delta_writes_recon_without_adjustment(client):
    psb, _exp, _inc, salary = await _bootstrap(client)
    await _seed_psb_balance(client, psb, salary, "10000")

    r = await client.post(
        f"/v1/accounts/{psb}/reconcile",
        json={"actual": "10000.00"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["delta"] == "0.00"
    assert body["adjustment_tx_id"] is None
    assert body["reconciliation_id"]


async def test_positive_delta_creates_income_adjustment(client):
    psb, _exp, other_inc, salary = await _bootstrap(client)
    await _seed_psb_balance(client, psb, salary, "10000")

    r = await client.post(
        f"/v1/accounts/{psb}/reconcile",
        json={"actual": "10120.00", "delta_category_id": other_inc, "note": "сверка май"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["delta"] == "120.00"
    assert body["adjustment_tx_id"] is not None

    # Account balance now matches actual.
    after = (await client.get(f"/v1/accounts/{psb}/balance")).json()
    assert after["current"] == "10120.00"


async def test_negative_delta_creates_expense_adjustment(client):
    psb, other_exp, _inc, salary = await _bootstrap(client)
    await _seed_psb_balance(client, psb, salary, "10000")

    r = await client.post(
        f"/v1/accounts/{psb}/reconcile",
        json={"actual": "9970.00", "delta_category_id": other_exp},
    )
    assert r.status_code == 200, r.text
    assert r.json()["delta"] == "-30.00"
    after = (await client.get(f"/v1/accounts/{psb}/balance")).json()
    assert after["current"] == "9970.00"


async def test_delta_without_category_rejected(client):
    psb, _exp, _inc, salary = await _bootstrap(client)
    await _seed_psb_balance(client, psb, salary, "10000")
    r = await client.post(
        f"/v1/accounts/{psb}/reconcile",
        json={"actual": "10100"},
    )
    assert r.status_code == 422
    assert "category" in r.json()["error"]["message"].lower()


async def test_wrong_category_kind_rejected(client):
    psb, _exp, other_inc, salary = await _bootstrap(client)
    await _seed_psb_balance(client, psb, salary, "10000")
    # Negative delta with income category → should fail validation.
    r = await client.post(
        f"/v1/accounts/{psb}/reconcile",
        json={"actual": "9000", "delta_category_id": other_inc},
    )
    assert r.status_code == 422
