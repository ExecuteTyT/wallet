"""ПСБ PDF statement parsing — best-effort.

Real ПСБ PDFs vary by month/region. This implementation works on common
2-line-per-transaction layouts: "DD.MM.YYYY ... description" followed by
"amount" on the next line. Anything we can't parse is returned with
`amount=None` so the user can see and decide in preview.

When the format changes, this is the file that breaks first — the CSV path
is the recommended fallback.
"""

from __future__ import annotations

import io
import re
from datetime import datetime
from decimal import Decimal

from pypdf import PdfReader

from hisab.services.import_csv import PreviewResult, _parse_amount, _parse_date

DATE_RE = re.compile(r"(\d{2}\.\d{2}\.\d{4})")
AMOUNT_RE = re.compile(r"-?\s?\d[\d\s]*[.,]\d{2}\b")


def _extract_text(blob: bytes) -> list[str]:
    reader = PdfReader(io.BytesIO(blob))
    lines: list[str] = []
    for page in reader.pages:
        text = page.extract_text() or ""
        lines.extend(line.strip() for line in text.splitlines() if line.strip())
    return lines


def _split_blocks(lines: list[str]) -> list[list[str]]:
    """Group lines into transaction blocks starting with a date."""
    blocks: list[list[str]] = []
    cur: list[str] = []
    for line in lines:
        if DATE_RE.match(line):
            if cur:
                blocks.append(cur)
            cur = [line]
        elif cur:
            cur.append(line)
    if cur:
        blocks.append(cur)
    return blocks


def parse_block(block: list[str]) -> tuple[datetime | None, Decimal | None, str, str | None]:
    head = block[0]
    m = DATE_RE.match(head)
    date = _parse_date(m.group(1)) if m else None
    body = " ".join(block).strip()
    amount_match = None
    for m2 in AMOUNT_RE.finditer(body):
        amount_match = m2
    amount = _parse_amount(amount_match.group(0)) if amount_match else None
    desc = body
    if amount_match:
        desc = (body[: amount_match.start()] + body[amount_match.end() :]).strip()
    if date:
        # Strip the leading date from the description so it reads cleanly.
        desc = re.sub(r"^\s*\d{2}\.\d{2}\.\d{4}\s*", "", desc).strip()
    return date, amount, desc[:200], None


def preview_pdf(content: bytes, filename: str) -> PreviewResult:
    lines = _extract_text(content)
    blocks = _split_blocks(lines)
    rows: list[dict] = []
    for i, block in enumerate(blocks):
        date, amount, desc, cp = parse_block(block)
        rows.append(
            {
                "index": i,
                "cells": {
                    "Дата": date.isoformat() if date else "",
                    "Сумма": str(amount) if amount is not None else "",
                    "Описание": desc,
                    "Контрагент": cp or "",
                },
                "raw": block,
            }
        )
    headers = ["Дата", "Сумма", "Описание", "Контрагент"]
    return PreviewResult(
        encoding="pdf",
        delimiter="",
        headers=headers,
        rows=rows,
        suggested_mapping={
            "date": "Дата",
            "amount": "Сумма",
            "description": "Описание",
            "counterparty": "Контрагент",
        },
        filename=filename,
    )
