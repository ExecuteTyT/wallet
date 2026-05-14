from __future__ import annotations

import pytest

pytestmark = pytest.mark.asyncio


async def test_onboarded_flag_starts_false(client):
    r = await client.get("/v1/auth/me")
    assert r.status_code == 200
    body = r.json()
    assert body["onboarded"] is False


async def test_patch_me_sets_onboarded(client):
    await client.get("/v1/auth/me")
    r = await client.patch("/v1/auth/me", json={"onboarded": True})
    assert r.status_code == 200, r.text
    assert r.json()["onboarded"] is True
    # And it persists for the next request.
    me = (await client.get("/v1/auth/me")).json()
    assert me["onboarded"] is True
