from __future__ import annotations

import pytest

pytestmark = pytest.mark.asyncio


async def _bootstrap_and_pick(client):
    """Force first-login bootstrap and return (psb_id, zanachka_id, food_cat_id, salary_cat_id)."""
    await client.get("/v1/auth/me")
    accounts = (await client.get("/v1/accounts")).json()
    psb = next(a for a in accounts if a["name"] == "ПСБ карта")
    zan = next(a for a in accounts if a["name"] == "Заначка")
    cats_exp = (await client.get("/v1/categories?kind=expense")).json()
    food = next(c for c in cats_exp if c["name"] == "Продукты")
    cats_inc = (await client.get("/v1/categories?kind=income")).json()
    salary = next(c for c in cats_inc if c["name"] == "Зарплата/гонорар")
    return psb["id"], zan["id"], food["id"], salary["id"]


async def test_create_expense_decreases_asset_balance(client):
    psb, _, food, _ = await _bootstrap_and_pick(client)
    r = await client.post(
        "/v1/transactions",
        json={
            "type": "expense",
            "amount": "350.00",
            "occurred_at": "2026-05-13T12:00:00+03:00",
            "account_id": psb,
            "category_id": food,
            "description": "Магнит",
        },
    )
    assert r.status_code == 201, r.text
    tx = r.json()
    assert tx["type"] == "expense"
    assert tx["amount"] == "350.00"
    assert len(tx["postings"]) == 2
    sides = {p["side"]: p["amount"] for p in tx["postings"]}
    assert sides["debit"] == sides["credit"] == "350.00"

    # PSB balance dropped.
    balance = (await client.get(f"/v1/accounts/{psb}/balance")).json()
    assert balance["current"] == "-350.00"


async def test_create_income_increases_asset_balance(client):
    psb, _, _, salary = await _bootstrap_and_pick(client)
    r = await client.post(
        "/v1/transactions",
        json={
            "type": "income",
            "amount": "100000.00",
            "occurred_at": "2026-05-13T12:00:00+03:00",
            "account_id": psb,
            "category_id": salary,
            "description": "Зарплата май",
        },
    )
    assert r.status_code == 201, r.text
    balance = (await client.get(f"/v1/accounts/{psb}/balance")).json()
    assert balance["current"] == "100000.00"


async def test_transfer_between_accounts(client):
    psb, zan, _, salary = await _bootstrap_and_pick(client)
    # Seed PSB.
    await client.post(
        "/v1/transactions",
        json={
            "type": "income",
            "amount": "10000",
            "occurred_at": "2026-05-13T12:00:00+03:00",
            "account_id": psb,
            "category_id": salary,
        },
    )
    r = await client.post(
        "/v1/transactions/transfer",
        json={
            "amount": "3000",
            "occurred_at": "2026-05-13T12:30:00+03:00",
            "from_account_id": psb,
            "to_account_id": zan,
            "description": "В заначку",
        },
    )
    assert r.status_code == 201, r.text
    assert r.json()["type"] == "transfer"
    b_psb = (await client.get(f"/v1/accounts/{psb}/balance")).json()
    b_zan = (await client.get(f"/v1/accounts/{zan}/balance")).json()
    assert b_psb["current"] == "7000.00"
    assert b_zan["current"] == "3000.00"


async def test_transfer_same_account_rejected(client):
    psb, _, _, _ = await _bootstrap_and_pick(client)
    r = await client.post(
        "/v1/transactions/transfer",
        json={
            "amount": "100",
            "occurred_at": "2026-05-13T12:00:00+03:00",
            "from_account_id": psb,
            "to_account_id": psb,
        },
    )
    assert r.status_code == 422
    assert "differ" in r.json()["error"]["message"].lower()


async def test_patch_transaction_recreates_postings_correctly(client):
    psb, _, food, _ = await _bootstrap_and_pick(client)
    create = await client.post(
        "/v1/transactions",
        json={
            "type": "expense",
            "amount": "100",
            "occurred_at": "2026-05-13T12:00:00+03:00",
            "account_id": psb,
            "category_id": food,
        },
    )
    tx_id = create.json()["id"]
    assert (await client.get(f"/v1/accounts/{psb}/balance")).json()["current"] == "-100.00"

    # Edit amount to 400; net effect should be -400.
    patch = await client.patch(
        f"/v1/transactions/{tx_id}", json={"amount": "400"}
    )
    assert patch.status_code == 200, patch.text
    assert patch.json()["amount"] == "400.00"
    assert (await client.get(f"/v1/accounts/{psb}/balance")).json()["current"] == "-400.00"


async def test_delete_transaction_restores_balance(client):
    psb, _, food, _ = await _bootstrap_and_pick(client)
    create = await client.post(
        "/v1/transactions",
        json={
            "type": "expense",
            "amount": "250",
            "occurred_at": "2026-05-13T12:00:00+03:00",
            "account_id": psb,
            "category_id": food,
        },
    )
    tx_id = create.json()["id"]
    assert (await client.get(f"/v1/accounts/{psb}/balance")).json()["current"] == "-250.00"

    d = await client.delete(f"/v1/transactions/{tx_id}")
    assert d.status_code == 204
    assert (await client.get(f"/v1/accounts/{psb}/balance")).json()["current"] == "0.00"

    g = await client.get(f"/v1/transactions/{tx_id}")
    assert g.status_code == 404


async def test_list_filters_and_cursor_pagination(client):
    psb, _, food, salary = await _bootstrap_and_pick(client)

    # Create 25 mixed transactions.
    for i in range(15):
        await client.post(
            "/v1/transactions",
            json={
                "type": "expense",
                "amount": str(i + 1),
                "occurred_at": f"2026-05-{(i % 28) + 1:02d}T12:00:00+03:00",
                "account_id": psb,
                "category_id": food,
                "description": f"Расход {i}",
            },
        )
    for i in range(10):
        await client.post(
            "/v1/transactions",
            json={
                "type": "income",
                "amount": str((i + 1) * 1000),
                "occurred_at": f"2026-05-{(i % 28) + 1:02d}T12:00:00+03:00",
                "account_id": psb,
                "category_id": salary,
            },
        )

    # type filter
    r = await client.get("/v1/transactions?type=expense&limit=100")
    body = r.json()
    assert len(body["items"]) == 15
    assert all(t["type"] == "expense" for t in body["items"])

    # cursor pagination
    page1 = (await client.get("/v1/transactions?limit=10")).json()
    assert len(page1["items"]) == 10
    assert page1["next_cursor"] is not None
    page2 = (await client.get(f"/v1/transactions?limit=10&cursor={page1['next_cursor']}")).json()
    assert len(page2["items"]) == 10
    page3 = (await client.get(f"/v1/transactions?limit=10&cursor={page2['next_cursor']}")).json()
    assert len(page3["items"]) == 5
    assert page3["next_cursor"] is None

    # Disjoint IDs across pages.
    all_ids = {t["id"] for t in page1["items"] + page2["items"] + page3["items"]}
    assert len(all_ids) == 25

    # full-text on description
    rq = await client.get("/v1/transactions?q=Расход 3")
    qbody = rq.json()
    assert all("Расход" in t["description"] for t in qbody["items"])


async def test_create_expense_with_negative_amount_rejected(client):
    psb, _, food, _ = await _bootstrap_and_pick(client)
    r = await client.post(
        "/v1/transactions",
        json={
            "type": "expense",
            "amount": "-10",
            "occurred_at": "2026-05-13T12:00:00+03:00",
            "account_id": psb,
            "category_id": food,
        },
    )
    assert r.status_code == 422


async def test_expense_with_income_category_rejected(client):
    psb, _, _, salary = await _bootstrap_and_pick(client)
    r = await client.post(
        "/v1/transactions",
        json={
            "type": "expense",
            "amount": "100",
            "occurred_at": "2026-05-13T12:00:00+03:00",
            "account_id": psb,
            "category_id": salary,  # income kind
        },
    )
    assert r.status_code == 422
    assert "kind 'expense'" in r.json()["error"]["message"]
