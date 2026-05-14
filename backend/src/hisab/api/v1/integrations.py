"""Manage external integrations (currently: ЮKassa)."""

from __future__ import annotations

import logging
import uuid

import httpx
from fastapi import APIRouter, status
from sqlalchemy import select

from hisab.config import get_settings
from hisab.deps import AuthedSession
from hisab.errors import ApiError
from hisab.models import Account, Integration
from hisab.models.enums import AccountType
from hisab.schemas import IntegrationRead, YooKassaIntegrationCreate
from hisab.services import yookassa as yk

log = logging.getLogger(__name__)

router = APIRouter(prefix="/integrations", tags=["integrations"])


def _mask(shop_id: str) -> str:
    if len(shop_id) <= 4:
        return "*" * len(shop_id)
    return "*" * (len(shop_id) - 4) + shop_id[-4:]


async def _to_read(session, integ: Integration) -> IntegrationRead:
    shop_masked: str | None = None
    try:
        creds = yk.creds_from_integration(integ)
        shop_masked = _mask(creds.shop_id)
    except Exception:
        pass
    _ = session
    return IntegrationRead(
        id=integ.id,
        kind=integ.kind,
        is_active=integ.is_active,
        target_account_id=integ.target_account_id,
        project_id=integ.project_id,
        last_sync_at=integ.last_sync_at,
        created_at=integ.created_at,
        shop_id_masked=shop_masked,
    )


@router.get("", response_model=list[IntegrationRead])
async def list_integrations(ctx: AuthedSession):
    session, _ = ctx
    rows = (await session.scalars(select(Integration))).all()
    return [await _to_read(session, i) for i in rows]


@router.post("/yookassa", response_model=IntegrationRead, status_code=status.HTTP_201_CREATED)
async def upsert_yookassa(payload: YooKassaIntegrationCreate, ctx: AuthedSession):
    session, current = ctx

    # Validate target_account is the user's asset account.
    if payload.target_account_id is not None:
        acc = await session.scalar(
            select(Account).where(Account.id == payload.target_account_id)
        )
        if acc is None:
            raise ApiError(404, "NOT_FOUND", "target account not found")
        if acc.type != AccountType.asset.value:
            raise ApiError(422, "VALIDATION_ERROR", "target account must be asset")

    encrypted = yk.encrypt_creds(payload.shop_id.strip(), payload.secret_key.strip())

    existing = await session.scalar(
        select(Integration).where(Integration.kind == "yookassa")
    )
    if existing is not None:
        existing.config_encrypted = encrypted
        existing.target_account_id = payload.target_account_id
        existing.project_id = payload.project_id
        existing.is_active = True
        await session.flush()
        integ = existing
    else:
        integ = Integration(
            user_id=current.user.id,
            kind="yookassa",
            config_encrypted=encrypted,
            target_account_id=payload.target_account_id,
            project_id=payload.project_id,
            is_active=True,
        )
        session.add(integ)
        await session.flush()

    # Register the webhook with ЮKassa. Soft-fail if their API is down — the
    # creds are saved so the user can retry without re-entering.
    settings = get_settings()
    webhook_url = f"https://api.{_app_host(settings.miniapp_url)}/webhooks/yookassa"
    try:
        await yk.register_webhook_for(integ, webhook_url=webhook_url)
    except httpx.HTTPError as exc:
        log.warning("yookassa webhook registration failed: %s", exc)
        # Do not raise — keep the creds saved.
    return await _to_read(session, integ)


@router.delete("/{integration_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_integration(integration_id: uuid.UUID, ctx: AuthedSession):
    session, _ = ctx
    integ = await session.scalar(select(Integration).where(Integration.id == integration_id))
    if integ is None:
        raise ApiError(404, "NOT_FOUND", "integration not found")
    integ.is_active = False
    await session.flush()
    return None


def _app_host(miniapp_url: str) -> str:
    """Pull the bare host out of `https://app.hisab.app` → `hisab.app`."""
    from urllib.parse import urlparse

    host = urlparse(miniapp_url).hostname or ""
    return host.removeprefix("app.")
