"""Export user data as a streaming ZIP archive (CSV files per table)."""

from __future__ import annotations

import csv
import io
import zipfile
from collections.abc import Iterable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from hisab.deps import AuthedSession
from hisab.models import (
    Account,
    Category,
    Goal,
    Posting,
    Project,
    Reconciliation,
    Transaction,
)

router = APIRouter(prefix="/export", tags=["export"])


def _serialize(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return f"{value:.2f}"
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _csv_bytes(headers: list[str], rows: Iterable[Iterable[Any]]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(headers)
    for row in rows:
        w.writerow(_serialize(v) for v in row)
    return buf.getvalue().encode("utf-8")


async def _build_archive(session) -> io.BytesIO:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        # accounts
        accs = (await session.scalars(select(Account))).all()
        zf.writestr(
            "accounts.csv",
            _csv_bytes(
                [
                    "id",
                    "name",
                    "type",
                    "subtype",
                    "currency",
                    "opening_balance",
                    "current_balance",
                    "is_archived",
                    "created_at",
                ],
                (
                    [
                        a.id,
                        a.name,
                        a.type,
                        a.subtype,
                        a.currency,
                        a.opening_balance,
                        a.current_balance,
                        a.is_archived,
                        a.created_at,
                    ]
                    for a in accs
                ),
            ),
        )

        # categories
        cats = (await session.scalars(select(Category))).all()
        zf.writestr(
            "categories.csv",
            _csv_bytes(
                ["id", "name", "kind", "parent_id", "icon", "color", "is_archived"],
                (
                    [c.id, c.name, c.kind, c.parent_id, c.icon, c.color, c.is_archived]
                    for c in cats
                ),
            ),
        )

        # projects
        projects = (await session.scalars(select(Project))).all()
        zf.writestr(
            "projects.csv",
            _csv_bytes(
                ["id", "code", "name", "color", "icon", "is_active"],
                (
                    [p.id, p.code, p.name, p.color, p.icon, p.is_active]
                    for p in projects
                ),
            ),
        )

        # goals
        goals = (await session.scalars(select(Goal))).all()
        zf.writestr(
            "goals.csv",
            _csv_bytes(
                [
                    "id",
                    "envelope_account_id",
                    "name",
                    "target_amount",
                    "target_date",
                    "status",
                ],
                (
                    [
                        g.id,
                        g.envelope_account_id,
                        g.name,
                        g.target_amount,
                        g.target_date,
                        g.status,
                    ]
                    for g in goals
                ),
            ),
        )

        # transactions
        txs = (await session.scalars(select(Transaction).order_by(Transaction.occurred_at))).all()
        zf.writestr(
            "transactions.csv",
            _csv_bytes(
                [
                    "id",
                    "type",
                    "source",
                    "amount",
                    "currency",
                    "occurred_at",
                    "description",
                    "counterparty",
                    "project_id",
                    "external_id",
                ],
                (
                    [
                        t.id,
                        t.type,
                        t.source,
                        t.amount,
                        t.currency,
                        t.occurred_at,
                        t.description,
                        t.counterparty,
                        t.project_id,
                        t.external_id,
                    ]
                    for t in txs
                ),
            ),
        )

        # postings
        postings = (await session.scalars(select(Posting))).all()
        zf.writestr(
            "postings.csv",
            _csv_bytes(
                ["id", "transaction_id", "account_id", "side", "amount"],
                ([p.id, p.transaction_id, p.account_id, p.side, p.amount] for p in postings),
            ),
        )

        # reconciliations
        recs = (await session.scalars(select(Reconciliation))).all()
        zf.writestr(
            "reconciliations.csv",
            _csv_bytes(
                [
                    "id",
                    "account_id",
                    "expected",
                    "actual",
                    "delta",
                    "adjustment_tx_id",
                    "note",
                    "created_at",
                ],
                (
                    [
                        r.id,
                        r.account_id,
                        r.expected,
                        r.actual,
                        r.delta,
                        r.adjustment_tx_id,
                        r.note,
                        r.created_at,
                    ]
                    for r in recs
                ),
            ),
        )

        zf.writestr(
            "README.txt",
            (
                "Hisab data export\n"
                f"Generated: {datetime.now(UTC).isoformat()}\n"
                "All money fields are decimal strings with 2 dp.\n"
            ).encode(),
        )
    buf.seek(0)
    return buf


@router.get("/all")
async def export_all(ctx: AuthedSession):
    session, _ = ctx
    archive = await _build_archive(session)
    filename = f"hisab-export-{datetime.now(UTC).strftime('%Y%m%dT%H%M')}.zip"
    return StreamingResponse(
        iter([archive.getvalue()]),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
