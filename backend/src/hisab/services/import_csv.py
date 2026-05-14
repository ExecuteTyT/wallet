"""CSV statement parsing + dedupe.

ПСБ-style CSV: semicolon or comma separated, often Windows-1251 encoded.
We auto-detect encoding via `chardet` and delimiter from the first non-empty
line. The actual column-to-field mapping is decided by the client during the
two-phase import (`preview` → user adjusts mapping → `commit`).
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Literal

import chardet
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from hisab.models import Account, Category, Transaction
from hisab.models.enums import AccountType, TxSource
from hisab.services import ledger

PreviewKind = Literal["expense", "income", "skip"]


@dataclass(frozen=True, slots=True)
class ParsedRow:
    """A normalized row after parsing the raw CSV; mapping comes from the client."""

    index: int
    date: datetime | None
    amount: Decimal | None
    description: str | None
    counterparty: str | None
    raw: list[str]


@dataclass(frozen=True, slots=True)
class PreviewResult:
    encoding: str
    delimiter: str
    headers: list[str]
    rows: list[dict]
    suggested_mapping: dict[str, str]
    filename: str


@dataclass(frozen=True, slots=True)
class CommitRow:
    """A row the user has confirmed for import."""

    date: datetime
    amount: Decimal
    description: str | None
    counterparty: str | None
    kind: PreviewKind
    category_id: uuid.UUID | None  # required if kind != skip


def detect_encoding(blob: bytes) -> str:
    if not blob:
        return "utf-8"
    guess = chardet.detect(blob[:8192])
    enc = (guess.get("encoding") or "").lower()
    if enc.startswith("windows") or enc.startswith("cp"):
        return enc
    return enc or "utf-8"


def detect_delimiter(sample: str) -> str:
    # ПСБ CSVs are mostly `;`. Fall back to sniffer for safety.
    counts = {c: sample.count(c) for c in (";", ",", "\t", "|")}
    return max(counts, key=counts.get) if max(counts.values()) > 0 else ","


def _parse_date(value: str) -> datetime | None:
    value = value.strip()
    if not value:
        return None
    candidates = (
        "%d.%m.%Y %H:%M:%S",
        "%d.%m.%Y %H:%M",
        "%d.%m.%Y",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d",
        "%d/%m/%Y",
    )
    for fmt in candidates:
        try:
            dt = datetime.strptime(value, fmt)
            return dt.replace(tzinfo=UTC)
        except ValueError:
            continue
    return None


_AMOUNT_RE = re.compile(r"[^\d\-,.]")


def _parse_amount(value: str) -> Decimal | None:
    s = value.strip().replace(" ", "").replace(" ", "")  # noqa: RUF001 — NBSP intentional
    s = _AMOUNT_RE.sub("", s)
    s = s.replace(",", ".")
    if not s or s in ("-", "."):
        return None
    try:
        return Decimal(s).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return None


def _suggest_mapping(headers: list[str]) -> dict[str, str]:
    lower = [h.strip().lower() for h in headers]
    mapping: dict[str, str] = {}
    keys = {
        "date": ("дата", "date", "дата операции", "operation date", "transaction_date"),
        "amount": ("сумма", "amount", "сумма операции", "value"),
        "description": ("описание", "назначение", "details", "description", "purpose"),
        "counterparty": ("контрагент", "merchant", "корреспондент", "получатель", "payee"),
    }
    for field, opts in keys.items():
        for i, h in enumerate(lower):
            if any(opt in h for opt in opts):
                mapping[field] = headers[i]
                break
    return mapping


def preview_csv(content: bytes, filename: str) -> PreviewResult:
    encoding = detect_encoding(content)
    try:
        text = content.decode(encoding, errors="replace")
    except LookupError:
        text = content.decode("utf-8", errors="replace")
        encoding = "utf-8"

    sample = text[:4096]
    delim = detect_delimiter(sample)
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    rows = list(reader)
    if not rows:
        return PreviewResult(
            encoding=encoding,
            delimiter=delim,
            headers=[],
            rows=[],
            suggested_mapping={},
            filename=filename,
        )
    headers = [h.strip() for h in rows[0]]
    data_rows = rows[1:]
    body: list[dict] = []
    for i, r in enumerate(data_rows[:500]):  # cap preview at 500 rows
        body.append(
            {
                "index": i,
                "cells": dict(zip(headers, r, strict=False)),
                "raw": r,
            }
        )
    return PreviewResult(
        encoding=encoding,
        delimiter=delim,
        headers=headers,
        rows=body,
        suggested_mapping=_suggest_mapping(headers),
        filename=filename,
    )


def apply_mapping(
    row_cells: dict[str, str],
    *,
    mapping: dict[str, str],
    index: int,
    raw: list[str],
) -> ParsedRow:
    return ParsedRow(
        index=index,
        date=_parse_date(row_cells.get(mapping.get("date", ""), "")) if mapping.get("date") else None,
        amount=_parse_amount(row_cells.get(mapping.get("amount", ""), "")) if mapping.get("amount") else None,
        description=(row_cells.get(mapping.get("description", "")) or None) if mapping.get("description") else None,
        counterparty=(row_cells.get(mapping.get("counterparty", "")) or None) if mapping.get("counterparty") else None,
        raw=raw,
    )


# ---------- dedupe ----------


def _normalize(s: str | None) -> str:
    if not s:
        return ""
    return re.sub(r"\s+", " ", s).strip().lower()


def row_external_id(filename: str, index: int) -> str:
    return hashlib.sha256(f"{filename}:{index}".encode()).hexdigest()[:32]


async def find_duplicate(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    amount: Decimal,
    date: datetime,
    counterparty: str | None,
    description: str | None,
) -> Transaction | None:
    """Loose dupe match: amount within 0.01, date within ±1 day, similar counterparty."""
    from datetime import timedelta

    cp = _normalize(counterparty) or _normalize(description)
    stmt = select(Transaction).where(
        Transaction.user_id == user_id,
        Transaction.amount.between(amount - Decimal("0.01"), amount + Decimal("0.01")),
        and_(
            Transaction.occurred_at >= date - timedelta(days=1),
            Transaction.occurred_at <= date + timedelta(days=1),
        ),
    )
    rows = (await session.scalars(stmt)).all()
    if not cp:
        return rows[0] if rows else None
    for r in rows:
        if cp and (
            _normalize(r.counterparty) == cp or _normalize(r.description) == cp
        ):
            return r
    # When counterparty doesn't match exactly, a same amount + same day still
    # often means a duplicate (e.g. import after webhook).
    return rows[0] if rows else None


# ---------- commit ----------


@dataclass(frozen=True, slots=True)
class CommitResult:
    imported: int
    skipped: int
    errors: list[str]


async def commit_rows(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    account_id: uuid.UUID,
    filename: str,
    rows: list[CommitRow],
    dedupe: bool = True,
) -> CommitResult:
    asset = await session.scalar(select(Account).where(Account.id == account_id))
    if asset is None or asset.type != AccountType.asset.value:
        raise ValueError("account_id must reference an asset account")

    imported = 0
    skipped = 0
    errors: list[str] = []

    for idx, r in enumerate(rows):
        if r.kind == "skip":
            skipped += 1
            continue
        if r.amount <= 0 or r.category_id is None:
            errors.append(f"row {idx}: amount or category missing")
            continue
        if dedupe:
            dup = await find_duplicate(
                session,
                user_id=user_id,
                amount=r.amount,
                date=r.date,
                counterparty=r.counterparty,
                description=r.description,
            )
            if dup is not None:
                skipped += 1
                continue

        ext_id = row_external_id(filename, idx)
        category = await session.scalar(
            select(Category).where(Category.id == r.category_id)
        )
        if category is None:
            errors.append(f"row {idx}: category not found")
            continue
        try:
            if r.kind == "expense":
                if category.kind != AccountType.expense.value:
                    errors.append(f"row {idx}: expected expense category")
                    continue
                await ledger.create_expense(
                    session,
                    user_id=user_id,
                    amount=r.amount,
                    account_id=account_id,
                    category_id=r.category_id,
                    occurred_at=r.date,
                    description=r.description,
                    counterparty=r.counterparty,
                    source=TxSource.import_csv,
                    external_id=ext_id,
                )
            else:  # income
                if category.kind != AccountType.income.value:
                    errors.append(f"row {idx}: expected income category")
                    continue
                await ledger.create_income(
                    session,
                    user_id=user_id,
                    amount=r.amount,
                    account_id=account_id,
                    category_id=r.category_id,
                    occurred_at=r.date,
                    description=r.description,
                    counterparty=r.counterparty,
                    source=TxSource.import_csv,
                    external_id=ext_id,
                )
            imported += 1
        except Exception as exc:
            msg = str(exc).lower()
            if "duplicate" in msg or "unique" in msg:
                skipped += 1
                continue
            errors.append(f"row {idx}: {exc}")

    # Defer creating the ImportBatch row to the endpoint so the OR aggregate
    # work stays out of this pure-service function.
    _ = or_  # silence import; used by future filter tweaks
    return CommitResult(imported=imported, skipped=skipped, errors=errors)
