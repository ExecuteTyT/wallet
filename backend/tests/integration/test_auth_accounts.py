from __future__ import annotations

import pytest

pytestmark = pytest.mark.asyncio


async def test_first_login_creates_user_and_seeds_defaults(client):
    r = await client.get("/v1/auth/me")
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["is_new"] is True
    assert data["accounts_count"] == 2  # ПСБ + Заначка
    assert data["user"]["first_name"] == "Ali"


async def test_second_login_is_idempotent(client):
    r1 = await client.get("/v1/auth/me")
    assert r1.json()["is_new"] is True
    r2 = await client.get("/v1/auth/me")
    assert r2.status_code == 200
    assert r2.json()["is_new"] is False
    assert r2.json()["accounts_count"] == 2


async def test_default_projects_and_categories_seeded(client):
    await client.get("/v1/auth/me")
    r = await client.get("/v1/projects")
    codes = {p["code"] for p in r.json()}
    assert codes == {"braid", "makon", "fastener", "neomax", "freelance"}

    re = await client.get("/v1/categories?kind=expense")
    names = {c["name"] for c in re.json()}
    assert "Продукты" in names
    assert "Прочее" in names
    ri = await client.get("/v1/categories?kind=income")
    inames = {c["name"] for c in ri.json()}
    assert "Зарплата/гонорар" in inames


async def test_account_crud(client):
    await client.get("/v1/auth/me")
    # Create
    r = await client.post(
        "/v1/accounts",
        json={"name": "Тинькофф", "type": "asset", "subtype": "card", "opening_balance": "1500.00"},
    )
    assert r.status_code == 201, r.text
    acc = r.json()
    assert acc["current_balance"] == "1500.00"

    # List
    rl = await client.get("/v1/accounts")
    assert len(rl.json()) == 3

    # Patch (opening_balance bump)
    rp = await client.patch(f"/v1/accounts/{acc['id']}", json={"opening_balance": "2000.00"})
    assert rp.status_code == 200
    assert rp.json()["opening_balance"] == "2000.00"
    assert rp.json()["current_balance"] == "2000.00"

    # Archive
    rd = await client.delete(f"/v1/accounts/{acc['id']}")
    assert rd.status_code == 204
    rl2 = await client.get("/v1/accounts")
    assert all(a["id"] != acc["id"] for a in rl2.json())
    rl3 = await client.get("/v1/accounts?include_archived=true")
    assert any(a["id"] == acc["id"] for a in rl3.json())


async def test_balance_endpoint(client):
    me = await client.get("/v1/auth/me")
    assert me.status_code == 200
    accounts = (await client.get("/v1/accounts")).json()
    psb = next(a for a in accounts if a["name"] == "ПСБ карта")
    r = await client.get(f"/v1/accounts/{psb['id']}/balance")
    assert r.status_code == 200
    body = r.json()
    assert body["opening"] == "0.00"
    assert body["current"] == "0.00"
    assert body["expected"] == "0.00"


async def test_rls_blocks_cross_user_account_read(client_factory):
    async with client_factory(tg_id=10001, first_name="Alice") as alice:
        await alice.get("/v1/auth/me")
        a = (await alice.post(
            "/v1/accounts",
            json={"name": "ALICE_PRIVATE", "type": "asset", "opening_balance": "100"},
        )).json()
        alice_acc_id = a["id"]

    async with client_factory(tg_id=10002, first_name="Bob") as bob:
        await bob.get("/v1/auth/me")
        rb = await bob.get(f"/v1/accounts/{alice_acc_id}")
        # RLS should hide Alice's account from Bob → 404.
        assert rb.status_code == 404, rb.text
        rl = await bob.get("/v1/accounts")
        names = {a["name"] for a in rl.json()}
        assert "ALICE_PRIVATE" not in names
