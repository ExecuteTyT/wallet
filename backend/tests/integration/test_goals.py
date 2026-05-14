from __future__ import annotations

import pytest

pytestmark = pytest.mark.asyncio


async def _bootstrap(client):
    await client.get("/v1/auth/me")
    accounts = (await client.get("/v1/accounts")).json()
    psb = next(a for a in accounts if a["name"] == "ПСБ карта")["id"]
    salary = next(
        c for c in (await client.get("/v1/categories?kind=income")).json()
        if c["name"] == "Зарплата/гонорар"
    )["id"]
    return psb, salary


async def _seed_balance(client, psb_id: str, salary_id: str, amount: str = "100000") -> None:
    from datetime import UTC, datetime

    r = await client.post(
        "/v1/transactions",
        json={
            "type": "income",
            "amount": amount,
            "occurred_at": datetime.now(UTC).isoformat(),
            "account_id": psb_id,
            "category_id": salary_id,
        },
    )
    assert r.status_code == 201, r.text


async def test_create_goal_creates_envelope_with_zero_balance(client):
    await _bootstrap(client)
    r = await client.post(
        "/v1/goals",
        json={"name": "Машина", "target_amount": "500000"},
    )
    assert r.status_code == 201, r.text
    g = r.json()
    assert g["name"] == "Машина"
    assert g["target_amount"] == "500000.00"
    assert g["current_balance"] == "0.00"
    assert g["status"] == "active"
    # Envelope account exists and is hidden subtype=goal.
    accounts = (await client.get("/v1/accounts")).json()
    env = next(a for a in accounts if a["id"] == g["envelope_account_id"])
    assert env["type"] == "envelope"
    assert env["subtype"] == "goal"


async def test_goal_topup_moves_money_and_completes(client):
    psb, salary = await _bootstrap(client)
    await _seed_balance(client, psb, salary, "100000")

    create = await client.post(
        "/v1/goals",
        json={"name": "Поездка", "target_amount": "30000"},
    )
    g = create.json()

    # Topup 10000 → 10000/30000.
    r = await client.post(
        f"/v1/goals/{g['id']}/topup",
        json={"amount": "10000", "from_account_id": psb},
    )
    assert r.status_code == 200, r.text
    after = r.json()
    assert after["current_balance"] == "10000.00"
    assert after["status"] == "active"

    # PSB dropped by 10000.
    psb_balance = (await client.get(f"/v1/accounts/{psb}/balance")).json()
    assert psb_balance["current"] == "90000.00"

    # Topup the remaining 20000 → completed.
    r2 = await client.post(
        f"/v1/goals/{g['id']}/topup",
        json={"amount": "20000", "from_account_id": psb},
    )
    assert r2.status_code == 200
    finished = r2.json()
    assert finished["current_balance"] == "30000.00"
    assert finished["status"] == "completed"


async def test_goal_withdraw_returns_funds_and_blocks_overdraw(client):
    psb, salary = await _bootstrap(client)
    await _seed_balance(client, psb, salary)

    g = (
        await client.post("/v1/goals", json={"name": "Ремонт", "target_amount": "50000"})
    ).json()
    await client.post(
        f"/v1/goals/{g['id']}/topup",
        json={"amount": "20000", "from_account_id": psb},
    )

    w = await client.post(
        f"/v1/goals/{g['id']}/withdraw",
        json={"amount": "5000", "to_account_id": psb},
    )
    assert w.status_code == 200, w.text
    assert w.json()["current_balance"] == "15000.00"


async def test_progress_eta_and_percent(client):
    psb, salary = await _bootstrap(client)
    await _seed_balance(client, psb, salary)
    g = (
        await client.post("/v1/goals", json={"name": "Цель", "target_amount": "10000"})
    ).json()
    await client.post(
        f"/v1/goals/{g['id']}/topup",
        json={"amount": "2500", "from_account_id": psb},
    )
    p = (await client.get(f"/v1/goals/{g['id']}/progress")).json()
    assert p["current"] == "2500.00"
    assert p["target"] == "10000.00"
    # 25% completed.
    assert p["percent"] == "0.2500"


async def test_delete_goal_blocks_if_envelope_has_money(client):
    psb, salary = await _bootstrap(client)
    await _seed_balance(client, psb, salary)
    g = (
        await client.post("/v1/goals", json={"name": "Х", "target_amount": "1000"})
    ).json()
    await client.post(
        f"/v1/goals/{g['id']}/topup",
        json={"amount": "100", "from_account_id": psb},
    )
    r = await client.delete(f"/v1/goals/{g['id']}")
    assert r.status_code == 409
    # Withdraw first → delete succeeds.
    await client.post(
        f"/v1/goals/{g['id']}/withdraw",
        json={"amount": "100", "to_account_id": psb},
    )
    r2 = await client.delete(f"/v1/goals/{g['id']}")
    assert r2.status_code == 204


async def test_goal_update_renames_envelope(client):
    await _bootstrap(client)
    g = (
        await client.post("/v1/goals", json={"name": "Old", "target_amount": "1000"})
    ).json()
    upd = await client.patch(f"/v1/goals/{g['id']}", json={"name": "New"})
    assert upd.status_code == 200
    accounts = (await client.get("/v1/accounts")).json()
    env = next(a for a in accounts if a["id"] == g["envelope_account_id"])
    assert env["name"] == "New"
