"""End-to-end analytics tests with a deterministic fixture.

We seed the user with a known set of transactions and assert that the API
returns exactly the same numbers a hand calculation would yield, plus that
Σ(debits) = Σ(credits) per account on the running balance.
"""

from __future__ import annotations

from datetime import UTC
from decimal import Decimal

import pytest

pytestmark = pytest.mark.asyncio


async def _bootstrap(client):
    await client.get("/v1/auth/me")
    accounts = (await client.get("/v1/accounts")).json()
    cats_exp = (await client.get("/v1/categories?kind=expense")).json()
    cats_inc = (await client.get("/v1/categories?kind=income")).json()
    projects = (await client.get("/v1/projects")).json()

    psb = next(a for a in accounts if a["name"] == "ПСБ карта")["id"]
    food = next(c for c in cats_exp if c["name"] == "Продукты")["id"]
    transport = next(c for c in cats_exp if c["name"] == "Транспорт")["id"]
    salary = next(c for c in cats_inc if c["name"] == "Зарплата/гонорар")["id"]
    braid = next(p for p in projects if p["code"] == "braid")["id"]
    return psb, food, transport, salary, braid


def _today_iso() -> str:
    """A timestamp that's guaranteed to fall inside `current_month`."""
    from datetime import datetime

    now = datetime.now(UTC).replace(hour=12, minute=0, second=0, microsecond=0)
    return now.replace(day=max(1, min(28, now.day))).isoformat()


async def _seed(client, psb, food, transport, salary, braid):
    iso = _today_iso()
    # 3 расхода = 1000, 250, 150 = 1400
    for amount, cat in [("1000", food), ("250", transport), ("150", food)]:
        r = await client.post(
            "/v1/transactions",
            json={
                "type": "expense",
                "amount": amount,
                "occurred_at": iso,
                "account_id": psb,
                "category_id": cat,
            },
        )
        assert r.status_code == 201, r.text
    # 2 дохода = 50000, 20000 = 70000 (один с проектом, один без)
    for amount, proj in [("50000", braid), ("20000", None)]:
        body = {
            "type": "income",
            "amount": amount,
            "occurred_at": iso,
            "account_id": psb,
            "category_id": salary,
        }
        if proj:
            body["project_id"] = proj
        r = await client.post("/v1/transactions", json=body)
        assert r.status_code == 201, r.text


async def test_dashboard_aggregates(client):
    psb, food, transport, salary, braid = await _bootstrap(client)
    await _seed(client, psb, food, transport, salary, braid)

    r = await client.get("/v1/dashboard")
    assert r.status_code == 200, r.text
    d = r.json()
    # PSB current_balance = 0 (opening) + 70000 (income) - 1400 (expense) = 68600
    psb_acc = next(a for a in d["accounts"] if a["name"] == "ПСБ карта")
    assert psb_acc["current_balance"] == "68600.00"
    # free_money = Σasset − Σenvelope = 68600 (Заначка=0, no envelopes)
    assert d["free_money"] == "68600.00"
    assert d["month"]["income"] == "70000.00"
    assert d["month"]["expense"] == "1400.00"
    # save_rate = (70000 - 1400) / 70000 ≈ 0.98
    rate = Decimal(d["month"]["save_rate"])
    assert rate == Decimal("0.98").quantize(Decimal("0.0001"))
    assert len(d["recent_transactions"]) == 5


async def test_expense_by_category(client):
    psb, food, transport, salary, braid = await _bootstrap(client)
    await _seed(client, psb, food, transport, salary, braid)
    r = await client.get("/v1/analytics/expense-by-category")
    body = r.json()
    by_name = {b["name"]: Decimal(b["total"]) for b in body}
    assert by_name["Продукты"] == Decimal("1150.00")
    assert by_name["Транспорт"] == Decimal("250.00")
    # Sorted by total desc.
    assert body[0]["name"] == "Продукты"


async def test_income_by_project(client):
    psb, food, transport, salary, braid = await _bootstrap(client)
    await _seed(client, psb, food, transport, salary, braid)
    r = await client.get("/v1/analytics/income-by-project")
    body = r.json()
    by_name = {b["name"]: Decimal(b["total"]) for b in body}
    assert by_name["Braid VPN"] == Decimal("50000.00")
    assert by_name["Без проекта"] == Decimal("20000.00")


async def test_save_rate_zero_when_no_income(client):
    psb, food, _, _, _ = await _bootstrap(client)
    await client.post(
        "/v1/transactions",
        json={
            "type": "expense",
            "amount": "100",
            "occurred_at": _today_iso(),
            "account_id": psb,
            "category_id": food,
        },
    )
    r = await client.get("/v1/analytics/summary")
    body = r.json()
    assert Decimal(body["income"]) == Decimal("0.00")
    assert Decimal(body["expense"]) == Decimal("100.00")
    assert Decimal(body["save_rate"]) == Decimal("0")


async def test_aggregates_match_account_balances(client):
    psb, food, transport, salary, braid = await _bootstrap(client)
    await _seed(client, psb, food, transport, salary, braid)

    # Pull the running balance for ПСБ via dashboard and compare with manual sum.
    d = (await client.get("/v1/dashboard")).json()
    psb_acc = next(a for a in d["accounts"] if a["name"] == "ПСБ карта")
    income = Decimal(d["month"]["income"])
    expense = Decimal(d["month"]["expense"])
    assert Decimal(psb_acc["current_balance"]) == income - expense  # 0 opening


async def test_income_vs_expense_returns_n_months(client):
    psb, _food, _, salary, _ = await _bootstrap(client)
    await client.post(
        "/v1/transactions",
        json={
            "type": "income",
            "amount": "1000",
            "occurred_at": _today_iso(),
            "account_id": psb,
            "category_id": salary,
        },
    )
    r = await client.get("/v1/analytics/income-vs-expense?n=3")
    body = r.json()
    assert len(body) == 3
    last = body[-1]
    assert Decimal(last["income"]) == Decimal("1000.00")
