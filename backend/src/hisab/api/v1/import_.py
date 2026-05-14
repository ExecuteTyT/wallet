"""Two-phase statement import: preview (parse) + commit (write).

Lives at `/v1/transactions/import/*` to match TZ §4.4.
"""

from __future__ import annotations

from fastapi import APIRouter, File, UploadFile, status

from hisab.deps import AuthedSession
from hisab.errors import ApiError
from hisab.models import ImportBatch
from hisab.schemas import (
    ImportCommitBody,
    ImportCommitResponse,
    ImportPreviewResponse,
)
from hisab.services import import_csv, import_pdf
from hisab.services.import_csv import CommitRow

router = APIRouter(prefix="/transactions/import", tags=["import"])

MAX_BYTES = 5 * 1024 * 1024  # 5 MB


@router.post("/preview", response_model=ImportPreviewResponse)
async def preview(file: UploadFile = File(...), ctx: AuthedSession = None):
    # `ctx` ensures the request is authenticated; we don't need the session here.
    assert ctx is not None
    blob = await file.read()
    if len(blob) > MAX_BYTES:
        raise ApiError(422, "VALIDATION_ERROR", "file too large (max 5 MB)")
    if not blob:
        raise ApiError(422, "VALIDATION_ERROR", "empty file")

    name = file.filename or "import"
    if name.lower().endswith(".pdf") or (file.content_type or "").endswith("pdf"):
        result = import_pdf.preview_pdf(blob, name)
    else:
        result = import_csv.preview_csv(blob, name)
    return ImportPreviewResponse(
        encoding=result.encoding,
        delimiter=result.delimiter,
        headers=result.headers,
        rows=result.rows,  # type: ignore[arg-type]
        suggested_mapping=result.suggested_mapping,
        filename=result.filename,
    )


@router.post(
    "/commit",
    response_model=ImportCommitResponse,
    status_code=status.HTTP_201_CREATED,
)
async def commit(body: ImportCommitBody, ctx: AuthedSession):
    session, current = ctx
    rows = [
        CommitRow(
            date=r.date,
            amount=r.amount,
            description=r.description,
            counterparty=r.counterparty,
            kind=r.kind,
            category_id=r.category_id,
        )
        for r in body.rows
    ]
    result = await import_csv.commit_rows(
        session,
        user_id=current.user.id,
        account_id=body.account_id,
        filename=body.filename,
        rows=rows,
        dedupe=body.dedupe,
    )
    session.add(
        ImportBatch(
            user_id=current.user.id,
            account_id=body.account_id,
            filename=body.filename,
            rows_total=len(body.rows),
            rows_imported=result.imported,
            rows_skipped=result.skipped,
        )
    )
    await session.flush()
    return ImportCommitResponse(
        imported=result.imported,
        skipped=result.skipped,
        errors=result.errors,
    )
