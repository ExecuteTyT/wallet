"""Export endpoint: a streaming ZIP with all user data as CSV."""

from __future__ import annotations

import io
import zipfile
from datetime import UTC, datetime

import pytest

pytestmark = pytest.mark.asyncio


async def _seed(client):
    await client.get("/v1/auth/me")
    accounts = (await client.get("/v1/accounts")).json()
    psb = next(a for a in accounts if a["name"] == "ПСБ карта")["id"]
    cats_exp = (await client.get("/v1/categories?kind=expense")).json()
    food = next(c for c in cats_exp if c["name"] == "Продукты")["id"]
    for amount in ("100", "250", "400"):
        await client.post(
            "/v1/transactions",
            json={
                "type": "expense",
                "amount": amount,
                "occurred_at": datetime.now(UTC).isoformat(),
                "account_id": psb,
                "category_id": food,
            },
        )


async def test_export_returns_zip_with_expected_files(client):
    await _seed(client)
    r = await client.get("/v1/export/all")
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/zip"
    blob = r.content
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        names = set(zf.namelist())
        assert "accounts.csv" in names
        assert "categories.csv" in names
        assert "projects.csv" in names
        assert "goals.csv" in names
        assert "transactions.csv" in names
        assert "postings.csv" in names
        assert "reconciliations.csv" in names
        assert "README.txt" in names

        # transactions CSV has 3 data rows + header.
        tx_lines = zf.read("transactions.csv").decode("utf-8").splitlines()
        assert len(tx_lines) == 4
        # postings: 3 txs × 2 postings = 6 + 1 header.
        post_lines = zf.read("postings.csv").decode("utf-8").splitlines()
        assert len(post_lines) == 7
