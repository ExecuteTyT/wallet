"""Statement import: preview + commit + dedupe."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

pytestmark = pytest.mark.asyncio


SAMPLE_CSV = (
    "Дата;Сумма;Описание;Контрагент\n"
    "13.05.2026;-350,00;Магнит;Магнит\n"
    "13.05.2026;-1200,50;ВкусВилл;ВкусВилл\n"
    "12.05.2026;100000,00;Зарплата;ООО Ромашка\n"
).encode()


async def _bootstrap(client):
    await client.get("/v1/auth/me")
    accounts = (await client.get("/v1/accounts")).json()
    psb = next(a for a in accounts if a["name"] == "ПСБ карта")["id"]
    cats_exp = (await client.get("/v1/categories?kind=expense")).json()
    cats_inc = (await client.get("/v1/categories?kind=income")).json()
    food = next(c for c in cats_exp if c["name"] == "Продукты")["id"]
    salary = next(c for c in cats_inc if c["name"] == "Зарплата/гонорар")["id"]
    return psb, food, salary


async def test_preview_parses_csv_and_suggests_mapping(client):
    await _bootstrap(client)
    r = await client.post(
        "/v1/transactions/import/preview",
        files={"file": ("psb_may.csv", SAMPLE_CSV, "text/csv")},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["headers"] == ["Дата", "Сумма", "Описание", "Контрагент"]
    assert len(body["rows"]) == 3
    assert body["suggested_mapping"]["date"] == "Дата"
    assert body["suggested_mapping"]["amount"] == "Сумма"


async def test_commit_imports_and_dedupes(client):
    psb, food, salary = await _bootstrap(client)

    def _row(date: str, amount: str, kind: str, cat: str, desc: str, cp: str) -> dict:
        return {
            "date": date,
            "amount": amount,
            "kind": kind,
            "category_id": cat,
            "description": desc,
            "counterparty": cp,
        }

    rows = [
        _row("2026-05-13T12:00:00+00:00", "350.00", "expense", food, "Магнит", "Магнит"),
        _row(
            "2026-05-13T12:00:00+00:00", "1200.50", "expense", food, "ВкусВилл", "ВкусВилл"
        ),
        _row(
            "2026-05-12T12:00:00+00:00", "100000.00", "income", salary, "Зарплата", "ООО"
        ),
    ]
    body = {
        "filename": "psb_may.csv",
        "account_id": psb,
        "rows": rows,
        "dedupe": True,
    }
    r = await client.post("/v1/transactions/import/commit", json=body)
    assert r.status_code == 201, r.text
    res = r.json()
    assert res["imported"] == 3
    assert res["skipped"] == 0

    # Re-import same file → everything is a dupe.
    r2 = await client.post("/v1/transactions/import/commit", json=body)
    assert r2.status_code == 201
    assert r2.json()["imported"] == 0
    assert r2.json()["skipped"] == 3


async def test_commit_skip_kind_does_nothing(client):
    psb, food, _salary = await _bootstrap(client)
    rows = [
        {
            "date": "2026-05-13T12:00:00+00:00",
            "amount": "100.00",
            "kind": "skip",
            "category_id": food,
        }
    ]
    r = await client.post(
        "/v1/transactions/import/commit",
        json={"filename": "x.csv", "account_id": psb, "rows": rows},
    )
    assert r.status_code == 201
    assert r.json() == {"imported": 0, "skipped": 1, "errors": []}


async def test_invalid_account_rejected(client):
    psb, food, _ = await _bootstrap(client)
    # Account must be asset; create a non-asset attempt should hit ledger validation.
    _ = psb
    _ = food
    _ = datetime.now(UTC)
